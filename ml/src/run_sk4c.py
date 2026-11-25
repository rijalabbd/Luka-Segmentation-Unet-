import asyncio
import csv
from datetime import datetime, timezone
import json
import logging
from pathlib import Path
import time
from typing import Any

from app.core.config import settings
from app.services.narrative import generate_longitudinal_narrative
from app.services.pac import calculate_relative_area, classify
from app.services.segmentation import load_segmentation_model, run_model_segmentation

DATASET_ROOT = Path("/lutseg_dataset")
SPLIT_V2_PATH = Path("/app/ml/data/splits/split_v2.json")
OUT_DIR = Path("/work_sk4")


class _EvalLogCapture(logging.Handler):
    def __init__(self) -> None:
        super().__init__(level=logging.WARNING)
        self.reason: str = ""
        self.rejected_clinician: str = ""
        self.rejected_patient: str = ""

    def clear_last(self) -> None:
        self.reason = ""
        self.rejected_clinician = ""
        self.rejected_patient = ""

    def emit(self, record: logging.LogRecord) -> None:
        msg = record.getMessage()
        args = record.args
        if isinstance(args, tuple) and len(args) == 3 and "validator_rejected:" in msg:
            self.reason = f"validator_rejected:{args[0]}"
            self.rejected_clinician = str(args[1])
            self.rejected_patient = str(args[2])
            return
        if "reason=" in msg:
            raw = msg.split("reason=", 1)[1].split()[0]
            if raw == "timeout":
                self.reason = "timeout"
            elif raw.startswith("http_error:"):
                code = raw.split(":", 1)[1]
                if code == "503":
                    self.reason = "http_503"
                elif code == "429":
                    self.reason = "http_429"
                elif code.startswith("4"):
                    self.reason = f"http_4xx_lain:{code}"
                else:
                    self.reason = f"http_error:{code}"
            elif raw == "invalid_json":
                self.reason = "json_rusak"
            else:
                self.reason = raw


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
    missing = [i for i in test_ids if i not in by_stem]
    if missing:
        raise FileNotFoundError(f"Citra uji tidak ditemukan: {missing}")
    return {i: by_stem[i] for i in test_ids}


def build_eval_pairs() -> list[dict[str, Any]]:
    with SPLIT_V2_PATH.open("r", encoding="utf-8") as f:
        manifest = json.load(f)
    test_patients: list[str] = manifest["test"]["patients"]
    test_ids: list[str] = manifest["test"]["images"]
    img_map = _discover_test_images()

    load_segmentation_model(require_exists=True)
    area_by_id: dict[str, float] = {}
    for image_id in test_ids:
        n_px, _ = run_model_segmentation(img_map[image_id].read_bytes())
        area_by_id[image_id] = round(calculate_relative_area(n_px), 2)

    # Kelompokkan citra per pasien sesuai urutan manifest split_v2
    patient_imgs: dict[str, list[str]] = {p: [] for p in test_patients}
    for image_id in test_ids:
        # Format ID: P10T_1 -> Patient_10
        num_prefix = image_id.split("T_")[0].lstrip("P")
        pid = f"Patient_{num_prefix}"
        patient_imgs[pid].append(image_id)

    pairs: list[dict[str, Any]] = []
    for pid in test_patients:
        imgs = patient_imgs[pid]
        base_id = imgs[0]
        a0 = area_by_id[base_id]
        for visit_id in imgs[1:]:
            at = area_by_id[visit_id]
            raw_delta = at - a0
            raw_pac = ((a0 - at) / a0) * 100.0 if a0 > 0.0 else None
            badge, trend_status = classify(raw_pac, raw_delta, "relative")
            pairs.append(
                {
                    "pair_id": f"{base_id}->{visit_id}",
                    "patient_id": pid,
                    "baseline_id": base_id,
                    "visit_id": visit_id,
                    "a0_pct": a0,
                    "at_pct": at,
                    "delta_a_pp": round(raw_delta, 2),
                    "pac_pct": round(raw_pac, 2) if raw_pac is not None else 0.0,
                    "badge": badge,
                    "trend_status": trend_status,
                }
            )

    if len(pairs) != 19:
        raise RuntimeError(f"Jumlah pasangan uji harus 19, ditemukan {len(pairs)}")

    # Pastikan angka contoh few-shot Prompt v2 (8.00, 6.00, 7.76, 6.40, 8.96) tidak muncul di a0/at evaluasi
    few_shot_nums = {8.00, 6.00, 7.76, 6.40, 8.96}
    for p in pairs:
        if p["a0_pct"] in few_shot_nums or p["at_pct"] in few_shot_nums:
            raise RuntimeError(f"Angka few-shot bertabrakan dengan data evaluasi: {p}")

    with (OUT_DIR / "sk4c_eval_inputs.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(
            f,
            fieldnames=[
                "pair_id",
                "patient_id",
                "baseline_id",
                "visit_id",
                "a0_pct",
                "at_pct",
                "delta_a_pp",
                "pac_pct",
                "badge",
                "trend_status",
            ],
        )
        w.writeheader()
        w.writerows(pairs)
    return pairs


async def run_evaluation(pairs: list[dict[str, Any]]) -> dict[str, Any]:
    api_key = settings.gemini_api_key.strip()
    if not api_key:
        raise RuntimeError("GEMINI_API_KEY tidak tersedia pada environment/.env.")

    logger = logging.getLogger("app.services.narrative")
    capture = _EvalLogCapture()
    logger.addHandler(capture)

    results: list[list[Any]] = []
    call_idx = 0
    stop_reason: str | None = None

    async def _invoke(kondisi: str, pair: dict[str, Any], model_name: str, prompt_ver: str) -> str:
        nonlocal call_idx
        call_idx += 1
        capture.clear_last()
        settings.gemini_model = model_name
        settings.gemini_prompt_version = prompt_ver
        call_utc = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        t0 = time.perf_counter()
        c_text, p_text, source = await generate_longitudinal_narrative(
            a0=float(pair["a0_pct"]),
            at=float(pair["at_pct"]),
            delta_a=float(pair["delta_a_pp"]),
            pac=float(pair["pac_pct"]),
            badge=pair["badge"],
            trend_status=pair["trend_status"],
            unit="%",
        )
        lat_ms = (time.perf_counter() - t0) * 1000.0
        alasan = "" if source == "llm" else capture.reason
        results.append(
            [
                call_idx,
                kondisi,
                pair["pair_id"],
                model_name,
                prompt_ver,
                call_utc,
                f"{lat_ms:.2f}",
                source,
                alasan,
                c_text,
                p_text,
                capture.rejected_clinician,
                capture.rejected_patient,
                "",
                "",
                "",
                "",
                "",
            ]
        )
        return alasan

    ab_start_utc = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    c_start_utc: str | None = None
    c_end_utc: str | None = None
    try:
        # Kondisi A (flash-lite + v1) & B (flash-lite + v2) berpasangan per pasangan
        for pair in pairs:
            for kondisi, prompt_ver in (("A", "v1"), ("B", "v2")):
                alasan = await _invoke(kondisi, pair, "gemini-3.5-flash-lite", prompt_ver)
                if alasan == "http_429":
                    stop_reason = f"http_429 pada kondisi {kondisi} pasangan {pair['pair_id']}"
                    break
            if stop_reason:
                break
        ab_end_utc = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

        # Kondisi C (gemini-3.5-flash + v2) setelah seluruh A/B selesai bila kuota tidak terkena 429
        if not stop_reason:
            c_start_utc = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
            for pair in pairs:
                alasan = await _invoke("C", pair, "gemini-3.5-flash", "v2")
                if alasan == "http_429":
                    stop_reason = f"http_429 pada kondisi C pasangan {pair['pair_id']}"
                    break
            c_end_utc = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    finally:
        logger.removeHandler(capture)

    with (OUT_DIR / "sk4c_eval_results.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(
            [
                "call_id",
                "kondisi",
                "pasangan",
                "model",
                "prompt_version",
                "timestamp_utc",
                "latensi_ms",
                "narrative_source",
                "kategori_alasan",
                "teks_narasi_klinisi",
                "teks_narasi_pasien",
                "teks_ditolak_klinisi",
                "teks_ditolak_pasien",
                "fabrikasi",
                "negasi",
                "kausalitas",
                "omisi",
                "catatan",
            ]
        )
        w.writerows(results)

    return {
        "total_calls": len(results),
        "ab_start_utc": ab_start_utc,
        "ab_end_utc": ab_end_utc,
        "c_start_utc": c_start_utc,
        "c_end_utc": c_end_utc,
        "stop_reason": stop_reason,
    }


async def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    pairs = build_eval_pairs()
    meta = await run_evaluation(pairs)
    print(json.dumps(meta, ensure_ascii=False))


if __name__ == "__main__":
    asyncio.run(main())
