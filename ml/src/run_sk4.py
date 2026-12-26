import argparse
import asyncio
import csv
import json
import logging
import math
from pathlib import Path
import shutil
import statistics
import time
from typing import Any

from httpx import ASGITransport, AsyncClient
from sqlalchemy import delete, text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

import app.models  # noqa: F401
from app.core.config import settings
from app.core.database import Base, get_db
from app.main import app
from app.models.patient import Patient, Visit
from app.services.narrative import generate_longitudinal_narrative
from app.services.segmentation import get_last_inference_ms, get_model_identity

DATASET_ROOT = Path("/lutseg_dataset")
SPLIT_V2_PATH = Path("/app/ml/data/splits/split_v2.json")
OUT_DIR = Path("/work_sk4")
TEMP_STORAGE = Path("/tmp/sk4_storage")

N_WARMUP = 3
N_REPS = 10


class _NarrativeReasonHandler(logging.Handler):
    def __init__(self) -> None:
        super().__init__(level=logging.WARNING)
        self.reasons: list[str] = []

    def emit(self, record: logging.LogRecord) -> None:
        msg = record.getMessage()
        marker = "reason="
        if marker in msg:
            after = msg.split(marker, 1)[1].split()[0]
            self.reasons.append(after)
        else:
            self.reasons.append(msg)


def _discover_test_images() -> dict[str, Path]:
    with SPLIT_V2_PATH.open("r", encoding="utf-8") as f:
        manifest = json.load(f)
    test_ids: list[str] = manifest["test"]["images"]

    images_root = DATASET_ROOT / "Images"
    scan_root = images_root if images_root.is_dir() else DATASET_ROOT
    by_stem: dict[str, Path] = {}
    for p in scan_root.rglob("*"):
        if p.is_file() and p.suffix.lower() in {".jpg", ".jpeg", ".png"}:
            by_stem[p.stem] = p

    ordered: dict[str, Path] = {}
    missing: list[str] = []
    for image_id in test_ids:
        if image_id not in by_stem:
            missing.append(image_id)
        else:
            ordered[image_id] = by_stem[image_id]
    if missing:
        raise FileNotFoundError(f"Citra uji split_v2 tidak ditemukan: {missing}")
    return ordered


def _percentile(sorted_vals: list[float], pct: float) -> float:
    if not sorted_vals:
        return 0.0
    if len(sorted_vals) == 1:
        return sorted_vals[0]
    rank = (pct / 100.0) * (len(sorted_vals) - 1)
    lo = math.floor(rank)
    hi = math.ceil(rank)
    if lo == hi:
        return sorted_vals[lo]
    frac = rank - lo
    return sorted_vals[lo] * (1.0 - frac) + sorted_vals[hi] * frac


def _calc_stats(values: list[float]) -> dict[str, float]:
    s = sorted(values)
    return {
        "n": float(len(s)),
        "mean": statistics.fmean(s),
        "median": statistics.median(s),
        "p95": _percentile(s, 95.0),
        "min": s[0],
        "max": s[-1],
    }


async def _ensure_clean_test_db() -> tuple[Any, async_sessionmaker[AsyncSession]]:
    test_url = settings.resolved_test_database_url
    admin_url = settings.database_url
    _, _, db_name = test_url.rpartition("/")
    admin_engine = create_async_engine(admin_url, isolation_level="AUTOCOMMIT", future=True)
    async with admin_engine.connect() as conn:
        exists = (
            await conn.execute(
                text("SELECT 1 FROM pg_database WHERE datname = :dbname"),
                {"dbname": db_name},
            )
        ).scalar_one_or_none()
        if exists is None:
            await conn.execute(text(f'CREATE DATABASE "{db_name}"'))
    await admin_engine.dispose()

    test_engine = create_async_engine(test_url, future=True, poolclass=NullPool)
    async with test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
        await conn.run_sync(Base.metadata.create_all)

    session_factory = async_sessionmaker(test_engine, expire_on_commit=False, class_=AsyncSession)
    return test_engine, session_factory


async def _reset_db(session_factory: async_sessionmaker[AsyncSession]) -> None:
    async with session_factory() as session:
        await session.execute(delete(Visit))
        await session.execute(delete(Patient))
        await session.commit()


async def run_part_b_timing(
    ac: AsyncClient,
    session_factory: async_sessionmaker[AsyncSession],
    image_map: dict[str, Path],
    reps: int = N_REPS,
) -> None:
    await _reset_db(session_factory)
    r_p = await ac.post(
        "/api/v1/patients",
        json={
            "id": "RM-SK4T",
            "nama": "Benchmark SK4",
            "umur": 52,
            "jk": "Laki-laki",
            "lokasi": "Plantar pedis",
            "consent": True,
            "is_demo": False,
        },
    )
    assert r_p.status_code == 201, r_p.text

    image_bytes_cache = {img_id: p.read_bytes() for img_id, p in image_map.items()}
    rows: list[list[Any]] = []
    first_id = next(iter(image_map))

    async def _timed_upload(phase: str, img_id: str, rep: int) -> None:
        raw_bytes = image_bytes_cache[img_id]
        t0 = time.perf_counter()
        resp = await ac.post(
            "/api/v1/patients/RM-SK4T/visits",
            data={"visit_date": "2026-11-24", "distance_confirmed": "true"},
            files={"file": (f"{img_id}.jpg", raw_bytes, "image/jpeg")},
        )
        e2e_ms = (time.perf_counter() - t0) * 1000.0
        infer_ms = get_last_inference_ms()
        payload = resp.json() if resp.status_code == 201 else {}
        rows.append(
            [
                phase,
                img_id,
                rep,
                resp.status_code,
                f"{e2e_ms:.3f}",
                f"{infer_ms:.3f}" if infer_ms is not None else "",
                payload.get("n_wound_px", ""),
                payload.get("area_pct", ""),
                len(raw_bytes),
            ]
        )

    # 1. Cold start (model belum dimuat di proses ini)
    await _timed_upload("cold_start", first_id, 0)

    # 2. Pemanasan 3x (dibuang dari statistik hangat)
    for w_i in range(1, N_WARMUP + 1):
        await _timed_upload("warmup", first_id, w_i)

    # 3. Benchmark hangat: 27 citra x reps kali
    for rep in range(1, reps + 1):
        for img_id in image_map:
            await _timed_upload("warm", img_id, rep)

    with (OUT_DIR / "sk4_timing_raw.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(
            [
                "phase",
                "image_id",
                "rep",
                "http_status",
                "end_to_end_ms",
                "model_inference_ms",
                "n_wound_px",
                "area_pct",
                "file_bytes",
            ]
        )
        w.writerows(rows)

    cold_rows = [r for r in rows if r[0] == "cold_start"]
    warm_rows = [r for r in rows if r[0] == "warm" and r[3] == 201]
    warm_e2e = [float(r[4]) for r in warm_rows]
    warm_inf = [float(r[5]) for r in warm_rows if r[5] != ""]

    s_e2e = _calc_stats(warm_e2e)
    s_inf = _calc_stats(warm_inf)
    cold_e2e = float(cold_rows[0][4])
    cold_inf = float(cold_rows[0][5])

    n_warm = len(warm_rows)
    ident = get_model_identity()
    summary_md = f"""# Ringkasan Kecepatan Segmentasi SK-4 (Bagian B)

- **Arsitektur**: `{ident.get("arch")}` (`input_size={ident.get("input_size")}`, `use_tta={ident.get("use_tta")}`, `normalization={ident.get("normalization")}`)
- **Perangkat Inferensi**: CPU (`torch.cuda.is_available() == False`, `_MODEL_DEVICE = cpu`)
- **Checkpoint**: `{ident.get("checkpoint_name")}` (`{ident.get("checkpoint_sha256_short")}`)
- **Sampel Uji**: 27 citra uji LUTSeg `split_v2`, masing-masing diulang {reps} kali (**{n_warm} pengukuran hangat**) setelah 1 *cold start* + 3 pemanasan yang dibuang.
- **Status HTTP 201**: {n_warm} / {27 * reps}

## Cold Start (Panggilan Pertama Kontainer Baru)

| Metrik | Nilai (ms) | Catatan |
|:--|:--:|:--|
| End-to-end (`POST /visits`) | {cold_e2e:.2f} | Termasuk pemuatan bobot `.pth` ke RAM CPU, dekode citra, inferensi, simpan PNG, & insert PostgreSQL |
| Inferensi model saja (`run_model_segmentation`) | {cold_inf:.2f} | Prapemrosesan `{ident.get("input_size")}x{ident.get("input_size")}` (TTA={ident.get("use_tta")}) + proyeksi `256x256` + encoding mask PNG |

## Panggilan Hangat (27 citra × {reps} pengulangan = {n_warm} observasi)

| Metrik | Mean (ms) | Median (ms) | P95 (ms) | Min (ms) | Maks (ms) |
|:--|--:|--:|--:|--:|--:|
| **End-to-end endpoint (`POST /visits`)** | {s_e2e["mean"]:.2f} | {s_e2e["median"]:.2f} | {s_e2e["p95"]:.2f} | {s_e2e["min"]:.2f} | {s_e2e["max"]:.2f} |
| **Inferensi model saja (`_LAST_INFERENCE_MS`)** | {s_inf["mean"]:.2f} | {s_inf["median"]:.2f} | {s_inf["p95"]:.2f} | {s_inf["min"]:.2f} | {s_inf["max"]:.2f} |

- **Data mentah**: `ml/experiments/sk4/sk4_timing_raw.csv` ({len(rows)} baris: 1 *cold start*, {N_WARMUP} *warmup*, {n_warm} *warm*).
- **Pembanding GPU**: **Tidak dijalankan** karena kontainer `woundai-backend` dan lingkungan Python host hanya memasang PyTorch CPU (`cuda=False`).
"""
    (OUT_DIR / "sk4_timing_summary.md").write_text(summary_md, encoding="utf-8")
    await ac.delete("/api/v1/patients/RM-SK4T")


async def run_part_a_functional(
    ac: AsyncClient,
    session_factory: async_sessionmaker[AsyncSession],
    image_map: dict[str, Path],
) -> list[dict[str, str]]:
    await _reset_db(session_factory)
    results: list[dict[str, str]] = []
    orig_gemini_key = settings.gemini_api_key
    orig_inferway_key = getattr(settings, "inferway_api_key", "")

    # F1: Daftar pasien baru dengan informed consent
    r_f1 = await ac.post(
        "/api/v1/patients",
        json={
            "id": "RM-SK401",
            "nama": "Uji Fungsi SK4",
            "umur": 45,
            "jk": "Perempuan",
            "lokasi": "Telapak kaki kanan",
            "consent": True,
            "is_demo": False,
        },
    )
    f1_ok = r_f1.status_code == 201 and r_f1.json().get("id") == "RM-SK401"
    results.append(
        {
            "id": "F1",
            "langkah": "Daftar pasien baru (dengan informed consent)",
            "hasil_diharapkan": "HTTP 201, pasien baru tercatat dengan is_demo=false",
            "hasil_aktual": f"HTTP {r_f1.status_code}, id={r_f1.json().get('id')}, status={r_f1.json().get('status')}",
            "status": "LULUS" if f1_ok else "GAGAL",
            "bukti": "POST /api/v1/patients -> 201 (RM-SK401)",
        }
    )

    # F2: Cari / pilih pasien lama
    r_f2_list = await ac.get("/api/v1/patients", params={"search": "RM-SK401", "is_demo": "false"})
    r_f2_one = await ac.get("/api/v1/patients/RM-SK401")
    found_ids = [item["id"] for item in r_f2_list.json()] if r_f2_list.status_code == 200 else []
    f2_ok = r_f2_list.status_code == 200 and "RM-SK401" in found_ids and r_f2_one.status_code == 200
    results.append(
        {
            "id": "F2",
            "langkah": "Cari/pilih pasien lama",
            "hasil_diharapkan": "Pasien RM-SK401 ditemukan pada daftar pencarian dan detail",
            "hasil_aktual": f"HTTP {r_f2_list.status_code}/{r_f2_one.status_code}, hasil pencarian={found_ids}",
            "status": "LULUS" if f2_ok else "GAGAL",
            "bukti": "GET /api/v1/patients?search=RM-SK401&is_demo=false & GET /api/v1/patients/RM-SK401",
        }
    )

    # F3: Unggah foto kunjungan 1 -> draf (P10T_1)
    r_f3 = await ac.post(
        "/api/v1/patients/RM-SK401/visits",
        data={"visit_date": "2026-10-01", "distance_confirmed": "true"},
        files={"file": ("P10T_1.jpg", image_map["P10T_1"].read_bytes(), "image/jpeg")},
    )
    d1 = r_f3.json()
    f3_ok = (
        r_f3.status_code == 201
        and d1.get("status") == "draft"
        and d1.get("n_wound_px", 0) > 0
        and d1.get("pac") is None
    )
    results.append(
        {
            "id": "F3",
            "langkah": "Unggah foto kunjungan 1 -> draf",
            "hasil_diharapkan": "HTTP 201, status=draft, luas luka terhitung, PAC kosong",
            "hasil_aktual": f"HTTP {r_f3.status_code}, id={d1.get('id')}, status={d1.get('status')}, area_pct={d1.get('area_pct')}%, pac={d1.get('pac')}",
            "status": "LULUS" if f3_ok else "GAGAL",
            "bukti": "POST /api/v1/patients/RM-SK401/visits (P10T_1.jpg)",
        }
    )

    # F4: Foto Ulang (timpa draf) dengan P10T_2
    r_f4 = await ac.post(
        "/api/v1/patients/RM-SK401/visits",
        data={"visit_date": "2026-10-01", "distance_confirmed": "true"},
        files={"file": ("P10T_2.jpg", image_map["P10T_2"].read_bytes(), "image/jpeg")},
    )
    d2 = r_f4.json()
    r_f4_old = await ac.get(f"/api/v1/visits/{d1['id']}")
    r_f4_list = await ac.get("/api/v1/patients/RM-SK401/visits", params={"status": "draft"})
    f4_ok = (
        r_f4.status_code == 201
        and d2.get("id") != d1.get("id")
        and r_f4_old.status_code == 404
        and len(r_f4_list.json()) == 1
    )
    results.append(
        {
            "id": "F4",
            "langkah": "Foto Ulang (timpa draf)",
            "hasil_diharapkan": "Draf lama dihapus (404), draf baru menggantikan, tepat 1 draf aktif",
            "hasil_aktual": f"HTTP {r_f4.status_code}, old_id={d1['id']}->HTTP {r_f4_old.status_code}, new_id={d2.get('id')} (area={d2.get('area_pct')}%), active_drafts={len(r_f4_list.json())}",
            "status": "LULUS" if f4_ok else "GAGAL",
            "bukti": "POST /api/v1/patients/RM-SK401/visits (P10T_2.jpg) + GET ?status=draft",
        }
    )

    # F5: Konfirmasi kunjungan 1 -> baseline, tanpa Gemini
    r_f5 = await ac.post(f"/api/v1/visits/{d2['id']}/confirm", json={})
    v1 = r_f5.json()
    f5_ok = (
        r_f5.status_code == 200
        and v1.get("status") == "final"
        and v1.get("visit_index") == 1
        and v1.get("pac") is None
        and v1.get("narrative_source") is None
    )
    results.append(
        {
            "id": "F5",
            "langkah": "Konfirmasi kunjungan 1 -> baseline, tanpa Gemini",
            "hasil_diharapkan": "HTTP 200, status=final, visit_index=1, PAC & narasi kosong",
            "hasil_aktual": f"HTTP {r_f5.status_code}, status={v1.get('status')}, idx={v1.get('visit_index')}, A0={v1.get('area_pct')}%, pac={v1.get('pac')}, narrative_source={v1.get('narrative_source')}",
            "status": "LULUS" if f5_ok else "GAGAL",
            "bukti": f"POST /api/v1/visits/{d2['id']}/confirm",
        }
    )

    # F6: Unggah dan konfirmasi kunjungan 2 (P10T_3) -> PAC, status tren, dua narasi
    r_f6_up = await ac.post(
        "/api/v1/patients/RM-SK401/visits",
        data={"visit_date": "2026-10-15", "distance_confirmed": "true"},
        files={"file": ("P10T_3.jpg", image_map["P10T_3"].read_bytes(), "image/jpeg")},
    )
    r_f6 = await ac.post(f"/api/v1/visits/{r_f6_up.json()['id']}/confirm", json={})
    v2 = r_f6.json()
    f6_ok = (
        r_f6.status_code == 200
        and v2.get("status") == "final"
        and v2.get("visit_index") == 2
        and v2.get("pac") is not None
        and bool(v2.get("trend_status"))
        and bool(v2.get("clinician_notes"))
        and bool(v2.get("patient_narrative"))
    )
    results.append(
        {
            "id": "F6",
            "langkah": "Unggah dan konfirmasi kunjungan 2 -> PAC, status tren, dua narasi",
            "hasil_diharapkan": "HTTP 200, status=final, visit_index=2, PAC, trend_status, clinician_notes & patient_narrative terisi",
            "hasil_aktual": f"HTTP {r_f6.status_code}, At={v2.get('area_pct')}%, PAC={v2.get('pac')}%, tren='{v2.get('trend_status')}', source={v2.get('narrative_source')}",
            "status": "LULUS" if f6_ok else "GAGAL",
            "bukti": f"POST /visits/{v2.get('id')}/confirm (P10T_3.jpg)",
        }
    )

    # F7: Kalibrasi penggaris 2 titik (Patient_17: P17T_1 & P17T_2) -> luas cm²
    await ac.post(
        "/api/v1/patients",
        json={
            "id": "RM-SK417",
            "nama": "Kalibrasi P17",
            "umur": 55,
            "jk": "Laki-laki",
            "lokasi": "Plantar pedis",
            "consent": True,
            "is_demo": False,
        },
    )
    r_p17_1 = await ac.post(
        "/api/v1/patients/RM-SK417/visits",
        data={"visit_date": "2026-10-01", "distance_confirmed": "true"},
        files={"file": ("P17T_1.jpg", image_map["P17T_1"].read_bytes(), "image/jpeg")},
    )
    r_cal1 = await ac.put(
        f"/api/v1/visits/{r_p17_1.json()['id']}/calibration",
        json={"x1": 420.70, "y1": 126.47, "x2": 572.85, "y2": 121.22, "length_cm": 4.0},
    )
    await ac.post(f"/api/v1/visits/{r_p17_1.json()['id']}/confirm", json={})
    r_p17_2 = await ac.post(
        "/api/v1/patients/RM-SK417/visits",
        data={"visit_date": "2026-10-15", "distance_confirmed": "true"},
        files={"file": ("P17T_2.jpg", image_map["P17T_2"].read_bytes(), "image/jpeg")},
    )
    r_cal2 = await ac.put(
        f"/api/v1/visits/{r_p17_2.json()['id']}/calibration",
        json={"x1": 438.52, "y1": 146.84, "x2": 578.10, "y2": 135.76, "length_cm": 2.0},
    )
    r_c2_conf = await ac.post(f"/api/v1/visits/{r_p17_2.json()['id']}/confirm", json={})
    c2_v = r_c2_conf.json()
    f7_ok = (
        r_cal1.status_code == 200
        and r_cal1.json().get("measure_mode") == "calibrated"
        and (r_cal1.json().get("area_cm2") or 0) > 0
        and r_cal2.status_code == 200
        and c2_v.get("pac_basis") == "calibrated"
        and c2_v.get("pac_cm2") is not None
    )
    results.append(
        {
            "id": "F7",
            "langkah": "Kalibrasi penggaris 2 titik (Patient_17) -> luas cm²",
            "hasil_diharapkan": "Skala cm/px tersimpan, measure_mode=calibrated, area_cm2 & pac_cm2 terhitung",
            "hasil_aktual": f"HTTP {r_cal1.status_code}/{r_cal2.status_code}, T1={r_cal1.json().get('area_cm2')} cm2, T2={c2_v.get('area_cm2')} cm2, pac_basis={c2_v.get('pac_basis')}, pac_cm2={c2_v.get('pac_cm2')}%",
            "status": "LULUS" if f7_ok else "GAGAL",
            "bukti": "PUT /visits/{id}/calibration (P17T_1 & P17T_2)",
        }
    )

    # F8: Riwayat pasien (data grafik PAC & tabel kunjungan)
    r_f8 = await ac.get("/api/v1/patients/RM-SK401/visits", params={"status": "final"})
    hist = r_f8.json()
    f8_ok = (
        r_f8.status_code == 200
        and len(hist) == 2
        and hist[0]["visit_index"] == 1
        and hist[1]["visit_index"] == 2
        and hist[1]["pac"] == v2["pac"]
    )
    results.append(
        {
            "id": "F8",
            "langkah": "Riwayat pasien: grafik PAC dan tabel kunjungan",
            "hasil_diharapkan": "Daftar kunjungan final urut kronologis dengan A_t, PAC, dan status tren",
            "hasil_aktual": f"HTTP {r_f8.status_code}, n_visits={len(hist)}, T1={hist[0]['area_pct']}%, T2={hist[1]['area_pct']}% (PAC={hist[1]['pac']}%)",
            "status": "LULUS" if f8_ok else "GAGAL",
            "bukti": "GET /api/v1/patients/RM-SK401/visits?status=final",
        }
    )

    # F9: Hapus kunjungan terakhir (LIFO); tolak hapus kunjungan non-terakhir
    r_f9_non = await ac.delete(f"/api/v1/visits/{v1['id']}")
    r_f9_last = await ac.delete(f"/api/v1/visits/{v2['id']}")
    r_f9_after = await ac.get("/api/v1/patients/RM-SK401/visits", params={"status": "final"})
    f9_ok = (
        r_f9_non.status_code == 409
        and r_f9_last.status_code == 200
        and len(r_f9_after.json()) == 1
    )
    results.append(
        {
            "id": "F9",
            "langkah": "Hapus kunjungan terakhir (LIFO); tolak hapus kunjungan non-terakhir",
            "hasil_diharapkan": "Hapus T1 ditolak (409), hapus T2 berhasil (200)",
            "hasil_aktual": f"DELETE T1 -> HTTP {r_f9_non.status_code} (ditolak); DELETE T2 -> HTTP {r_f9_last.status_code}, tersisa={len(r_f9_after.json())}",
            "status": "LULUS" if f9_ok else "GAGAL",
            "bukti": f"DELETE /visits/{v1['id']} (409) & DELETE /visits/{v2['id']} (200)",
        }
    )

    # F10: Hapus seluruh data pasien
    r_f10_del = await ac.delete("/api/v1/patients/RM-SK401")
    r_f10_get = await ac.get("/api/v1/patients/RM-SK401")
    await ac.delete("/api/v1/patients/RM-SK417")
    f10_ok = r_f10_del.status_code == 200 and r_f10_get.status_code == 404
    results.append(
        {
            "id": "F10",
            "langkah": "Hapus seluruh data pasien",
            "hasil_diharapkan": "HTTP 200 pada DELETE dan pasien tidak lagi ditemukan (404)",
            "hasil_aktual": f"DELETE -> HTTP {r_f10_del.status_code}, GET ulang -> HTTP {r_f10_get.status_code}",
            "status": "LULUS" if f10_ok else "GAGAL",
            "bukti": "DELETE /api/v1/patients/RM-SK401 -> 200, GET -> 404",
        }
    )

    # F11: Input tidak valid (bukan gambar, >10 MB, tanpa foto)
    await ac.post(
        "/api/v1/patients",
        json={
            "id": "RM-SK411",
            "nama": "Uji Input Invalid",
            "umur": 40,
            "jk": "Laki-laki",
            "lokasi": "Punggung kaki",
            "consent": True,
            "is_demo": False,
        },
    )
    r_f11_txt = await ac.post(
        "/api/v1/patients/RM-SK411/visits",
        data={"visit_date": "2026-10-01", "distance_confirmed": "true"},
        files={"file": ("catatan.txt", b"bukan gambar", "text/plain")},
    )
    r_f11_big = await ac.post(
        "/api/v1/patients/RM-SK411/visits",
        data={"visit_date": "2026-10-01", "distance_confirmed": "true"},
        files={"file": ("besar.png", b"\x89PNG\r\n\x1a\n" + (b"0" * (10 * 1024 * 1024 + 128)), "image/png")},
    )
    r_f11_nof = await ac.post(
        "/api/v1/patients/RM-SK411/visits",
        data={"visit_date": "2026-10-01", "distance_confirmed": "true"},
    )
    r_f11_health = await ac.get("/api/v1/health")
    f11_ok = (
        r_f11_txt.status_code == 422
        and r_f11_big.status_code == 422
        and r_f11_nof.status_code == 422
        and r_f11_health.status_code == 200
    )
    results.append(
        {
            "id": "F11",
            "langkah": "Input tidak valid: bukan gambar, >10 MB, tanpa foto",
            "hasil_diharapkan": "Ditolak 422 dengan pesan jelas, server tetap sehat (200)",
            "hasil_aktual": f"txt={r_f11_txt.status_code}, >10MB={r_f11_big.status_code}, no_file={r_f11_nof.status_code}, health={r_f11_health.status_code}",
            "status": "LULUS" if f11_ok else "GAGAL",
            "bukti": "3x POST /visits invalid -> 422 & GET /health -> 200",
        }
    )

    # F12: LLM gagal (semua kunci kosong) -> fallback, kunjungan tetap tersimpan
    try:
        settings.gemini_api_key = ""
        if hasattr(settings, "inferway_api_key"):
            settings.inferway_api_key = ""
        r_f12_b = await ac.post(
            "/api/v1/patients/RM-SK411/visits",
            data={"visit_date": "2026-10-01", "distance_confirmed": "true"},
            files={"file": ("P10T_1.jpg", image_map["P10T_1"].read_bytes(), "image/jpeg")},
        )
        await ac.post(f"/api/v1/visits/{r_f12_b.json()['id']}/confirm", json={})
        r_f12_up2 = await ac.post(
            "/api/v1/patients/RM-SK411/visits",
            data={"visit_date": "2026-10-15", "distance_confirmed": "true"},
            files={"file": ("P10T_3.jpg", image_map["P10T_3"].read_bytes(), "image/jpeg")},
        )
        r_f12_c2 = await ac.post(f"/api/v1/visits/{r_f12_up2.json()['id']}/confirm", json={})
        f12_v = r_f12_c2.json()
        f12_ok = (
            r_f12_c2.status_code == 200
            and f12_v.get("status") == "final"
            and f12_v.get("narrative_source") == "template_fallback"
            and bool(f12_v.get("clinician_notes"))
            and bool(f12_v.get("patient_narrative"))
        )
        results.append(
            {
                "id": "F12",
                "langkah": "LLM gagal (kunci kosong) -> fallback, kunjungan tetap tersimpan",
                "hasil_diharapkan": "HTTP 200, status=final, narrative_source=template_fallback",
                "hasil_aktual": f"HTTP {r_f12_c2.status_code}, status={f12_v.get('status')}, source={f12_v.get('narrative_source')}",
                "status": "LULUS" if f12_ok else "GAGAL",
                "bukti": f"POST /visits/{f12_v.get('id')}/confirm (semua kunci LLM kosong)",
            }
        )
    finally:
        settings.gemini_api_key = orig_gemini_key
        if hasattr(settings, "inferway_api_key"):
            settings.inferway_api_key = orig_inferway_key
        await ac.delete("/api/v1/patients/RM-SK411")

    with (OUT_DIR / "sk4_functional.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(
            f, fieldnames=["id", "langkah", "hasil_diharapkan", "hasil_aktual", "status", "bukti"]
        )
        w.writeheader()
        w.writerows(results)
    return results


async def run_part_c_gemini() -> None:
    api_key = settings.gemini_api_key.strip()
    model_name = settings.gemini_model
    lat_path = OUT_DIR / "sk4_gemini_latency.csv"
    nar_path = OUT_DIR / "sk4_gemini_narrative.csv"

    if not api_key:
        with lat_path.open("w", newline="", encoding="utf-8") as f:
            csv.writer(f).writerow(["status", "detail"])
            csv.writer(f).writerow(["tidak_dijalankan", "GEMINI_API_KEY kosong"])
        with nar_path.open("w", newline="", encoding="utf-8") as f:
            csv.writer(f).writerow(
                ["id_contoh", "trend_case", "sumber", "model", "teks", "fabrikasi", "negasi", "kausalitas", "omisi", "catatan"]
            )
        return

    logger = logging.getLogger("app.services.narrative")
    handler = _NarrativeReasonHandler()
    logger.addHandler(handler)

    cases = [
        ("K4_menurun", 5.00, 3.50, -1.50, 30.0, "menurun", "Tren Menurun (Area Luka Mengecil)"),
        ("K5_stabil", 5.00, 4.90, -0.10, 2.0, "stabil", "Tren Stabil (Perubahan Minimal)"),
        ("K6_meningkat", 5.00, 6.50, 1.50, -30.0, "meningkat", "Tren Meningkat (Area Luka Membesar)"),
    ]

    latency_rows: list[list[Any]] = []
    narrative_rows: list[list[Any]] = []
    call_idx = 0
    stop_reason: str | None = None

    try:
        for rep in range(1, 6):
            if stop_reason:
                break
            for trend_case, a0, at, da, pac, badge, trend_label in cases:
                if call_idx >= 20:
                    stop_reason = "max_20_calls"
                    break
                call_idx += 1
                handler.reasons.clear()
                t0 = time.perf_counter()
                c_text, p_text, source = await generate_longitudinal_narrative(
                    a0=a0,
                    at=at,
                    delta_a=da,
                    pac=pac,
                    badge=badge,  # type: ignore[arg-type]
                    trend_status=trend_label,
                    unit="%",
                )
                lat_ms = (time.perf_counter() - t0) * 1000.0
                reason = "; ".join(handler.reasons) if handler.reasons else ("ok" if source == "llm" else "")
                latency_rows.append(
                    [call_idx, trend_case, rep, model_name, f"{lat_ms:.2f}", source, reason]
                )
                if rep == 1:
                    narrative_rows.append(
                        [f"SK4_{trend_case.upper()}_R{rep}_KLINISI", trend_case, source, model_name, c_text, "", "", "", "", ""]
                    )
                    narrative_rows.append(
                        [f"SK4_{trend_case.upper()}_R{rep}_PASIEN", trend_case, source, model_name, p_text, "", "", "", "", ""]
                    )
                if "429" in reason:
                    stop_reason = "rate_limit_429"
                    break
                if call_idx == 1 and any(code in reason for code in ("http_error:404", "http_error:401", "http_error:403")):
                    stop_reason = reason
                    break
    finally:
        logger.removeHandler(handler)

    with lat_path.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["call_id", "trend_case", "rep", "model", "latency_ms", "narrative_source", "fallback_reason"])
        w.writerows(latency_rows)

    with nar_path.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(
            ["id_contoh", "trend_case", "sumber", "model", "teks", "fabrikasi", "negasi", "kausalitas", "omisi", "catatan"]
        )
        w.writerows(narrative_rows)

    print(json.dumps({"part_c_calls": len(latency_rows), "stop_reason": stop_reason}, ensure_ascii=False))


async def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--reps", type=int, default=N_REPS)
    parser.add_argument("--skip-part-c", action="store_true")
    args = parser.parse_args()

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    if TEMP_STORAGE.exists():
        shutil.rmtree(TEMP_STORAGE)
    TEMP_STORAGE.mkdir(parents=True, exist_ok=True)

    orig_storage = settings.storage_dir
    settings.storage_dir = str(TEMP_STORAGE)
    image_map = _discover_test_images()
    test_engine, session_factory = await _ensure_clean_test_db()

    async def _override_get_db():
        async with session_factory() as session:
            yield session

    app.dependency_overrides.clear()
    app.dependency_overrides[get_db] = _override_get_db
    transport = ASGITransport(app=app)

    try:
        async with AsyncClient(transport=transport, base_url="http://sk4-local") as ac:
            await run_part_b_timing(ac, session_factory, image_map, reps=args.reps)
            func_res = await run_part_a_functional(ac, session_factory, image_map)
            print("PART_A_SUMMARY=", [(r["id"], r["status"]) for r in func_res])
        if not args.skip_part_c:
            await run_part_c_gemini()
    finally:
        await _reset_db(session_factory)
        app.dependency_overrides.clear()
        settings.storage_dir = orig_storage
        await test_engine.dispose()
        if TEMP_STORAGE.exists():
            shutil.rmtree(TEMP_STORAGE)


if __name__ == "__main__":
    asyncio.run(main())
