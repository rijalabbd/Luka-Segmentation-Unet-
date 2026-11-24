from collections.abc import AsyncGenerator
import io
import json
import logging
from pathlib import Path

from PIL import Image
import httpx
import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import delete
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from app.core.config import settings
from app.core.database import get_db
from app.main import app
from app.models.patient import Patient, Visit
from app.services import narrative as narrative_module
from app.services.narrative import (
    generate_fallback_narrative,
)
from app.services.pac import classify, evaluate_pac_and_trend
from app.services.segmentation import SegmentationFn, get_segmentation_service
from app.services.storage import generate_stub_binary_mask_png, resolve_storage_path

pytestmark = pytest.mark.asyncio(loop_scope="module")

# Pixel counts on 256x256 (65536 px) producing exact 2-decimal area_pct values:
# 3277 -> 5.00%, 3604 -> 5.50%, 2294 -> 3.50%, 3211 -> 4.90%, 4260 -> 6.50%
# 6554 -> 10.00%, 6226 -> 9.50%, 6219 -> 9.49%, 393 -> 0.60%, 374 -> 0.57%


def _make_png_bytes() -> bytes:
    img = Image.new("RGB", (64, 64), color=(180, 90, 80))
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def _override_px(n_px: int) -> None:
    def _custom_segment(_image_bytes: bytes) -> tuple[int, bytes]:
        return n_px, generate_stub_binary_mask_png(n_px)

    def _get_custom_service() -> SegmentationFn:
        return _custom_segment

    app.dependency_overrides[get_segmentation_service] = _get_custom_service


def _gemini_json_envelope(clinician_notes: str, patient_narrative: str) -> dict[str, object]:
    payload = {
        "clinician_notes": clinician_notes,
        "patient_narrative": patient_narrative,
    }
    return {
        "candidates": [
            {
                "content": {
                    "parts": [{"text": json.dumps(payload, ensure_ascii=False)}],
                }
            }
        ]
    }


async def _create_patient(
    ac: AsyncClient,
    rm_code: str,
    *,
    nama: str = "Pasien Uji SK3",
    lokasi: str = "Plantar pedis sinistra",
) -> None:
    resp = await ac.post(
        "/api/v1/patients",
        json={
            "id": rm_code,
            "nama": nama,
            "umur": 48,
            "jk": "Laki-laki",
            "lokasi": lokasi,
            "consent": True,
            "is_demo": False,
        },
    )
    assert resp.status_code == 201, resp.text


async def _upload_and_confirm(
    ac: AsyncClient,
    rm_code: str,
    *,
    n_px: int,
    visit_date: str,
    filename: str = "luka.png",
) -> dict[str, object]:
    _override_px(n_px)
    up = await ac.post(
        f"/api/v1/patients/{rm_code}/visits",
        data={"visit_date": visit_date, "distance_confirmed": "true"},
        files={"file": (filename, _make_png_bytes(), "image/png")},
    )
    assert up.status_code == 201, up.text
    draft = up.json()

    conf = await ac.post(f"/api/v1/visits/{draft['id']}/confirm", json={})
    assert conf.status_code == 200, conf.text
    return conf.json()


@pytest.fixture(autouse=True)
def _sk3_block_real_gemini(monkeypatch: pytest.MonkeyPatch) -> None:
    """Pastikan tidak ada pemanggilan API Gemini asli selama pengujian SK-3."""
    monkeypatch.setattr(settings, "gemini_api_key", "")
    original_post = httpx.AsyncClient.post

    async def _guarded_post(
        self: httpx.AsyncClient, url: httpx.URL | str, *args: object, **kwargs: object
    ) -> httpx.Response:
        if "generativelanguage.googleapis.com" in str(url):
            raise AssertionError(
                f"Panggilan Gemini asli dilarang pada pengujian SK-3 (url={url})."
            )
        return await original_post(self, url, *args, **kwargs)  # type: ignore[arg-type]

    monkeypatch.setattr(httpx.AsyncClient, "post", _guarded_post)


@pytest.fixture
async def sk3_client(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> AsyncGenerator[tuple[AsyncClient, Path], None]:
    monkeypatch.setattr(settings, "storage_dir", str(tmp_path))

    test_engine = create_async_engine(
        settings.resolved_test_database_url, future=True, poolclass=NullPool
    )
    TestSessionLocal = async_sessionmaker(
        test_engine, expire_on_commit=False, class_=AsyncSession
    )

    async with TestSessionLocal() as session:
        await session.execute(delete(Visit))
        await session.execute(delete(Patient))
        await session.commit()

    async def override_get_db() -> AsyncGenerator[AsyncSession, None]:
        async with TestSessionLocal() as session:
            yield session

    app.dependency_overrides[get_db] = override_get_db
    transport = ASGITransport(app=app)
    try:
        async with AsyncClient(transport=transport, base_url="http://test") as ac:
            yield ac, tmp_path
    finally:
        async with TestSessionLocal() as session:
            await session.execute(delete(Visit))
            await session.execute(delete(Patient))
            await session.commit()
        app.dependency_overrides.clear()
        await test_engine.dispose()


async def test_k1_upload_first_visit_draft_no_pac_no_llm(
    sk3_client: tuple[AsyncClient, Path],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """K1: Unggah foto kunjungan 1 pasien baru -> draf, PAC kosong, LLM tidak dipanggil."""
    ac, _ = sk3_client
    monkeypatch.setattr(settings, "gemini_api_key", "mock-sk3-key")

    llm_calls = 0

    async def _spy_gemini(*args: object, **kwargs: object) -> dict[str, object]:
        nonlocal llm_calls
        llm_calls += 1
        return _gemini_json_envelope("tidak", "terpanggil")

    monkeypatch.setattr(narrative_module, "request_gemini_api", _spy_gemini)

    await _create_patient(ac, "RM-9301")
    _override_px(3277)
    resp = await ac.post(
        "/api/v1/patients/RM-9301/visits",
        data={"visit_date": "2026-10-01", "distance_confirmed": "true"},
        files={"file": ("k1.png", _make_png_bytes(), "image/png")},
    )
    assert resp.status_code == 201, resp.text
    data = resp.json()

    assert data["status"] == "draft"
    assert data["visit_index"] is None
    assert data["n_wound_px"] == 3277
    assert data["area_pct"] == 5.0
    assert data["delta_area"] is None
    assert data["pac"] is None
    assert data["trend_status"] is None
    assert data["clinician_notes"] is None
    assert data["patient_narrative"] is None
    assert data["narrative_source"] is None
    assert llm_calls == 0


async def test_k2_reupload_overwrites_draft_single_active_draft(
    sk3_client: tuple[AsyncClient, Path],
) -> None:
    """K2: Unggah foto baru sebelum konfirmasi (Foto Ulang) -> draf lama ditimpa, hanya 1 draf aktif."""
    ac, _ = sk3_client
    await _create_patient(ac, "RM-9302")

    _override_px(3277)
    r1 = await ac.post(
        "/api/v1/patients/RM-9302/visits",
        data={"visit_date": "2026-10-01", "distance_confirmed": "true"},
        files={"file": ("k2_awal.png", _make_png_bytes(), "image/png")},
    )
    assert r1.status_code == 201, r1.text
    d1 = r1.json()
    d1_img = resolve_storage_path(d1["image_path"])
    d1_msk = resolve_storage_path(d1["mask_path"])
    assert d1_img.exists() and d1_msk.exists()

    _override_px(3604)
    r2 = await ac.post(
        "/api/v1/patients/RM-9302/visits",
        data={"visit_date": "2026-10-01", "distance_confirmed": "true"},
        files={"file": ("k2_ulang.png", _make_png_bytes(), "image/png")},
    )
    assert r2.status_code == 201, r2.text
    d2 = r2.json()

    assert d2["id"] != d1["id"]
    assert d2["status"] == "draft"
    assert d2["n_wound_px"] == 3604
    assert d2["area_pct"] == 5.5
    assert not d1_img.exists() and not d1_msk.exists()
    assert (await ac.get(f"/api/v1/visits/{d1['id']}")).status_code == 404

    drafts_resp = await ac.get("/api/v1/patients/RM-9302/visits?status=draft")
    assert drafts_resp.status_code == 200
    drafts = drafts_resp.json()
    assert len(drafts) == 1
    assert drafts[0]["id"] == d2["id"]
    assert drafts[0]["area_pct"] == 5.5


async def test_k3_confirm_baseline_visit_persists_a0_skips_gemini(
    sk3_client: tuple[AsyncClient, Path],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """K3: Konfirmasi kunjungan ke-1 -> A0 tercatat permanen, PAC kosong, Gemini dilewati."""
    ac, _ = sk3_client
    monkeypatch.setattr(settings, "gemini_api_key", "mock-sk3-key")

    llm_calls = 0

    async def _spy_gemini(*args: object, **kwargs: object) -> dict[str, object]:
        nonlocal llm_calls
        llm_calls += 1
        return _gemini_json_envelope("tidak", "terpanggil")

    monkeypatch.setattr(narrative_module, "request_gemini_api", _spy_gemini)

    await _create_patient(ac, "RM-9303")
    confirmed = await _upload_and_confirm(
        ac, "RM-9303", n_px=3277, visit_date="2026-10-01", filename="k3.png"
    )

    assert confirmed["status"] == "final"
    assert confirmed["visit_index"] == 1
    assert confirmed["area_pct"] == 5.0
    assert confirmed["delta_area"] is None
    assert confirmed["pac"] is None
    assert confirmed["trend_status"] is None
    assert confirmed["clinician_notes"] is None
    assert confirmed["patient_narrative"] is None
    assert confirmed["narrative_source"] is None
    assert llm_calls == 0

    finals_resp = await ac.get("/api/v1/patients/RM-9303/visits?status=final")
    assert finals_resp.status_code == 200
    finals = finals_resp.json()
    assert len(finals) == 1
    assert finals[0]["id"] == confirmed["id"]
    assert finals[0]["area_pct"] == 5.0
    assert finals[0]["pac"] is None


async def test_k4_menurun_exact_values_and_mocked_llm(
    sk3_client: tuple[AsyncClient, Path],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """K4: A0=5,00; At=3,50 -> dA=-1,50 pp; PAC=+30,0%; status 'Tren Menurun'."""
    delta_raw, pac_raw, badge_raw, label_raw = evaluate_pac_and_trend(5.00, 3.50)
    assert delta_raw == pytest.approx(-1.50, abs=1e-9)
    assert pac_raw == pytest.approx(30.0, abs=1e-9)
    assert badge_raw == "menurun"
    assert label_raw == "Tren Menurun (Area Luka Mengecil)"

    ac, _ = sk3_client
    monkeypatch.setattr(settings, "gemini_api_key", "mock-sk3-key")

    async def _mock_gemini(*args: object, **kwargs: object) -> dict[str, object]:
        return _gemini_json_envelope(
            clinician_notes=(
                "Evaluasi T1 ke T2: Luas luka terukur menurun dari 5,00% menjadi 3,50% "
                "(ΔA -1,50 poin persentase, PAC +30,00%). Estimasi berdasarkan foto ini "
                "bukan diagnosis medis dan memerlukan pemeriksaan klinis langsung."
            ),
            patient_narrative=(
                "Berdasarkan estimasi foto, area luka terlihat mengecil sekitar 30,00% dari "
                "luas awal 3,50%. Tetap lanjutkan kontrol dengan perawat atau dokter karena "
                "hasil ini bukan diagnosis medis."
            ),
        )

    monkeypatch.setattr(narrative_module, "request_gemini_api", _mock_gemini)

    await _create_patient(ac, "RM-9304")
    await _upload_and_confirm(ac, "RM-9304", n_px=3277, visit_date="2026-10-01")
    v2 = await _upload_and_confirm(ac, "RM-9304", n_px=2294, visit_date="2026-10-15")

    assert v2["area_pct"] == 3.5
    assert v2["delta_area"] == -1.5
    assert v2["pac"] == 30.0
    assert v2["trend_status"] == "Tren Menurun (Area Luka Mengecil)"
    assert v2["narrative_source"] == "llm"

    fetched = await ac.get(f"/api/v1/visits/{v2['id']}")
    assert fetched.status_code == 200
    assert fetched.json()["pac"] == 30.0
    assert fetched.json()["delta_area"] == -1.5


async def test_k5_stabil_exact_values_and_mocked_llm(
    sk3_client: tuple[AsyncClient, Path],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """K5: A0=5,00; At=4,90 -> dA=-0,10 pp; PAC=+2,0%; status 'Tren Stabil'."""
    delta_raw, pac_raw, badge_raw, label_raw = evaluate_pac_and_trend(5.00, 4.90)
    assert delta_raw == pytest.approx(-0.10, abs=1e-9)
    assert pac_raw == pytest.approx(2.0, abs=1e-9)
    assert badge_raw == "stabil"
    assert label_raw == "Tren Stabil (Perubahan Minimal)"

    ac, _ = sk3_client
    monkeypatch.setattr(settings, "gemini_api_key", "mock-sk3-key")

    async def _mock_gemini(*args: object, **kwargs: object) -> dict[str, object]:
        return _gemini_json_envelope(
            clinician_notes=(
                "Evaluasi T1 ke T2: Luas luka relatif stabil dari 5,00% menjadi 4,90% "
                "(ΔA -0,10 poin persentase, PAC +2,00%). Hasil merupakan estimasi berdasarkan "
                "foto, bukan diagnosis medis, dan memerlukan pemeriksaan tenaga medis."
            ),
            patient_narrative=(
                "Berdasarkan estimasi foto, ukuran area luka terdeteksi relatif stabil sekitar "
                "2,00% perubahan dari sebelumnya. Tetap periksakan ke dokter atau perawat; "
                "informasi ini bukan diagnosis medis."
            ),
        )

    monkeypatch.setattr(narrative_module, "request_gemini_api", _mock_gemini)

    await _create_patient(ac, "RM-9305")
    await _upload_and_confirm(ac, "RM-9305", n_px=3277, visit_date="2026-10-01")
    v2 = await _upload_and_confirm(ac, "RM-9305", n_px=3211, visit_date="2026-10-15")

    assert v2["area_pct"] == 4.9
    assert v2["delta_area"] == -0.1
    assert v2["pac"] == 2.0
    assert v2["trend_status"] == "Tren Stabil (Perubahan Minimal)"
    assert v2["narrative_source"] == "llm"


async def test_k6_meningkat_exact_values_and_mocked_llm(
    sk3_client: tuple[AsyncClient, Path],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """K6: A0=5,00; At=6,50 -> dA=+1,50 pp; PAC=-30,0%; status 'Tren Meningkat'."""
    delta_raw, pac_raw, badge_raw, label_raw = evaluate_pac_and_trend(5.00, 6.50)
    assert delta_raw == pytest.approx(1.50, abs=1e-9)
    assert pac_raw == pytest.approx(-30.0, abs=1e-9)
    assert badge_raw == "meningkat"
    assert label_raw == "Tren Meningkat (Area Luka Membesar)"

    ac, _ = sk3_client
    monkeypatch.setattr(settings, "gemini_api_key", "mock-sk3-key")

    async def _mock_gemini(*args: object, **kwargs: object) -> dict[str, object]:
        return _gemini_json_envelope(
            clinician_notes=(
                "Evaluasi T1 ke T2: Area luka terukur membesar dari 5,00% menjadi 6,50% "
                "(ΔA +1,50 poin persentase, PAC -30,00%). Hasil merupakan estimasi berdasarkan "
                "foto dan memerlukan pemeriksaan klinis langsung."
            ),
            patient_narrative=(
                "Berdasarkan estimasi foto, area luka terdeteksi membesar sekitar 30,00% "
                "dibandingkan pemeriksaan awal. Segera konsultasikan kondisi ini kepada "
                "perawat atau dokter; hasil ini bukan diagnosis medis."
            ),
        )

    monkeypatch.setattr(narrative_module, "request_gemini_api", _mock_gemini)

    await _create_patient(ac, "RM-9306")
    await _upload_and_confirm(ac, "RM-9306", n_px=3277, visit_date="2026-10-01")
    v2 = await _upload_and_confirm(ac, "RM-9306", n_px=4260, visit_date="2026-10-15")

    assert v2["area_pct"] == 6.5
    assert v2["delta_area"] == 1.5
    assert v2["pac"] == -30.0
    assert v2["trend_status"] == "Tren Meningkat (Area Luka Membesar)"
    assert v2["narrative_source"] == "llm"


async def test_k7_boundary_five_percent_inclusive_and_floating_point_guard(
    sk3_client: tuple[AsyncClient, Path],
) -> None:
    """K7: Batas inklusif PAC tepat +5,0% & -5,0% masuk 'Tren Stabil', tahan galat floating-point."""
    # 1. Uji fungsi murni pada batas tepat
    d_pos, p_pos, b_pos, lbl_pos = evaluate_pac_and_trend(10.00, 9.50)
    assert d_pos == pytest.approx(-0.50, abs=1e-9)
    assert p_pos == pytest.approx(5.0, abs=1e-9)
    assert b_pos == "stabil"
    assert lbl_pos == "Tren Stabil (Perubahan Minimal)"

    d_neg, p_neg, b_neg, lbl_neg = evaluate_pac_and_trend(10.00, 10.50)
    assert d_neg == pytest.approx(0.50, abs=1e-9)
    assert p_neg == pytest.approx(-5.0, abs=1e-9)
    assert b_neg == "stabil"
    assert lbl_neg == "Tren Stabil (Perubahan Minimal)"

    # 2. Bukti ketahanan galat floating-point IEEE-754 nyata:
    # ((0.60 - 0.57) / 0.60) * 100.0 menghasilkan 5.000000000000004 > 5.0 di binary64!
    raw_ieee_pos = ((0.60 - 0.57) / 0.60) * 100.0
    assert raw_ieee_pos > 5.0
    _, pac_ieee_pos, badge_ieee_pos, _ = evaluate_pac_and_trend(0.60, 0.57)
    assert pac_ieee_pos == pytest.approx(5.0, abs=1e-12)
    assert badge_ieee_pos == "stabil"

    # Simetris negatif: ((0.30 - 0.315) / 0.30) * 100.0 = -5.000000000000004 < -5.0 di binary64
    raw_ieee_neg = ((0.30 - 0.315) / 0.30) * 100.0
    assert raw_ieee_neg < -5.0
    _, pac_ieee_neg, badge_ieee_neg, _ = evaluate_pac_and_trend(0.30, 0.315)
    assert badge_ieee_neg == "stabil"

    # Batas sub-mikro (5.000000001 dan -5.000000001) tetap Stabil, sedangkan 5.00001 / -5.00001 berpindah tren
    assert classify(5.000000001, -0.5, "relative")[0] == "stabil"
    assert classify(-5.000000001, 0.5, "relative")[0] == "stabil"
    assert classify(5.00001, -0.5, "relative")[0] == "menurun"
    assert classify(-5.00001, 0.5, "relative")[0] == "meningkat"

    # 3. Uji API end-to-end (A0=10,00 -> At=9,50; A0=0,60 -> At=0,57; serta 10,00 -> 9,49 keluar batas)
    ac, _ = sk3_client

    await _create_patient(ac, "RM-9307A")
    await _upload_and_confirm(ac, "RM-9307A", n_px=6554, visit_date="2026-10-01")
    v_exact = await _upload_and_confirm(ac, "RM-9307A", n_px=6226, visit_date="2026-10-15")
    assert v_exact["area_pct"] == 9.5
    assert v_exact["delta_area"] == -0.5
    assert v_exact["pac"] == 5.0
    assert v_exact["trend_status"] == "Tren Stabil (Perubahan Minimal)"

    await _create_patient(ac, "RM-9307B")
    await _upload_and_confirm(ac, "RM-9307B", n_px=393, visit_date="2026-10-01")
    v_ieee = await _upload_and_confirm(ac, "RM-9307B", n_px=374, visit_date="2026-10-15")
    assert v_ieee["area_pct"] == 0.57
    assert v_ieee["delta_area"] == -0.03
    assert v_ieee["pac"] == 5.0
    assert v_ieee["trend_status"] == "Tren Stabil (Perubahan Minimal)"

    await _create_patient(ac, "RM-9307C")
    await _upload_and_confirm(ac, "RM-9307C", n_px=6554, visit_date="2026-10-01")
    v_over = await _upload_and_confirm(ac, "RM-9307C", n_px=6219, visit_date="2026-10-15")
    assert v_over["area_pct"] == 9.49
    assert v_over["pac"] == 5.1
    assert v_over["trend_status"] == "Tren Menurun (Area Luka Mengecil)"


async def test_k8_simulated_gemini_foreign_number_anomaly_rejected_to_fallback(
    sk3_client: tuple[AsyncClient, Path],
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """K8: Respons Gemini simulasi memuat angka di luar input -> ditolak, dialihkan ke fallback."""
    ac, _ = sk3_client
    monkeypatch.setattr(settings, "gemini_api_key", "mock-sk3-key")

    async def _hallucinated_gemini(*args: object, **kwargs: object) -> dict[str, object]:
        return _gemini_json_envelope(
            clinician_notes=(
                "Evaluasi T1 ke T2: Luas luka menurun dari 5,00% menjadi 3,50% "
                "(ΔA -1,50 poin persentase, PAC +30,00%) dengan perkiraan 12,50% minggu depan. "
                "Hasil merupakan estimasi berdasarkan foto dan memerlukan pemeriksaan klinis."
            ),
            patient_narrative=(
                "Berdasarkan estimasi foto, area luka mengecil sekitar 30,00% dalam 14 hari. "
                "Tetap kontrol ke perawat atau dokter karena ini bukan diagnosis medis."
            ),
        )

    monkeypatch.setattr(narrative_module, "request_gemini_api", _hallucinated_gemini)

    await _create_patient(ac, "RM-9308")
    await _upload_and_confirm(ac, "RM-9308", n_px=3277, visit_date="2026-10-01")

    with caplog.at_level(logging.WARNING, logger="app.services.narrative"):
        v2 = await _upload_and_confirm(ac, "RM-9308", n_px=2294, visit_date="2026-10-15")

    expected_c, expected_p, expected_src = generate_fallback_narrative(
        5.0, 3.5, -1.5, 30.0, "menurun"
    )
    assert expected_src == "template_fallback"
    assert v2["narrative_source"] == "template_fallback"
    assert v2["clinician_notes"] == expected_c
    assert v2["patient_narrative"] == expected_p
    assert "validator_rejected:angka_asing:" in caplog.text

    persisted = await ac.get(f"/api/v1/visits/{v2['id']}")
    assert persisted.status_code == 200
    assert persisted.json()["narrative_source"] == "template_fallback"


async def test_k9_gemini_timeout_over_10s_and_errors_fallback_persisted(
    sk3_client: tuple[AsyncClient, Path],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """K9: Gemini timeout (>10 dtk) atau galat -> template_fallback, data kunjungan tetap final."""
    assert settings.gemini_timeout_seconds == 10.0

    ac, _ = sk3_client
    monkeypatch.setattr(settings, "gemini_api_key", "mock-sk3-key")

    await _create_patient(ac, "RM-9309")
    await _upload_and_confirm(ac, "RM-9309", n_px=3277, visit_date="2026-10-01")

    expected_c, expected_p, expected_src = generate_fallback_narrative(
        5.0, 3.5, -1.5, 30.0, "menurun"
    )
    assert expected_src == "template_fallback"

    observed_timeouts: list[float] = []

    async def _timeout_gemini(*args: object, **kwargs: object) -> dict[str, object]:
        observed_timeouts.append(float(kwargs["timeout_seconds"]))
        raise httpx.ReadTimeout("Simulasi timeout Gemini > 10 detik")

    async def _http_error_gemini(*args: object, **kwargs: object) -> dict[str, object]:
        observed_timeouts.append(float(kwargs["timeout_seconds"]))
        req = httpx.Request("POST", "https://example.invalid/gemini")
        resp = httpx.Response(503, request=req)
        raise httpx.HTTPStatusError("Service Unavailable", request=req, response=resp)

    async def _malformed_json_gemini(*args: object, **kwargs: object) -> dict[str, object]:
        observed_timeouts.append(float(kwargs["timeout_seconds"]))
        return {
            "candidates": [
                {"content": {"parts": [{"text": "{json_terpotong_tidak_valid"}]}}
            ]
        }

    scenarios = [
        ("2026-10-10", _timeout_gemini),
        ("2026-10-12", _http_error_gemini),
        ("2026-10-14", _malformed_json_gemini),
    ]
    for visit_date, failing_fn in scenarios:
        monkeypatch.setattr(narrative_module, "request_gemini_api", failing_fn)
        confirmed = await _upload_and_confirm(
            ac, "RM-9309", n_px=2294, visit_date=visit_date
        )
        assert confirmed["status"] == "final"
        assert confirmed["area_pct"] == 3.5
        assert confirmed["delta_area"] == -1.5
        assert confirmed["pac"] == 30.0
        assert confirmed["narrative_source"] == "template_fallback"
        assert confirmed["clinician_notes"] == expected_c
        assert confirmed["patient_narrative"] == expected_p

        persisted = await ac.get(f"/api/v1/visits/{confirmed['id']}")
        assert persisted.status_code == 200
        assert persisted.json()["status"] == "final"
        assert persisted.json()["narrative_source"] == "template_fallback"

    assert observed_timeouts == [10.0, 10.0, 10.0]


async def test_k10_gemini_http_payload_privacy_and_medical_word_guard(
    sk3_client: tuple[AsyncClient, Path],
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """K10: Payload HTTP Gemini hanya 5 field (tanpa citra/PII); narasi LLM & fallback aman."""
    ac, _ = sk3_client
    monkeypatch.setattr(settings, "gemini_api_key", "mock-sk3-key")

    captured_bodies: list[dict[str, object]] = []
    next_post = httpx.AsyncClient.post

    async def _mock_http_post(
        _self: httpx.AsyncClient,
        url: httpx.URL | str,
        *args: object,
        **kwargs: object,
    ) -> httpx.Response:
        if "generativelanguage.googleapis.com" not in str(url):
            return await next_post(_self, url, *args, **kwargs)  # type: ignore[arg-type]
        body = kwargs.get("json")
        assert isinstance(body, dict)
        captured_bodies.append(body)
        req = httpx.Request("POST", str(url))
        return httpx.Response(
            200,
            request=req,
            json=_gemini_json_envelope(
                clinician_notes=(
                    "Evaluasi T1 ke T2: Luas luka terukur menurun dari 5,00% menjadi 3,50% "
                    "(ΔA -1,50 poin persentase, PAC +30,00%). Hasil ini merupakan estimasi "
                    "berdasarkan foto, bukan diagnosis medis, dan memerlukan pemeriksaan klinis."
                ),
                patient_narrative=(
                    "Berdasarkan estimasi foto, area luka terlihat mengecil sekitar 30,00% "
                    "dibandingkan sebelumnya dengan luas saat ini 3,50%. Tetap ikuti jadwal "
                    "kontrol dengan perawat atau dokter; informasi ini bukan diagnosis medis."
                ),
            ),
        )

    monkeypatch.setattr(httpx.AsyncClient, "post", _mock_http_post)

    await _create_patient(
        ac,
        "RM-9310",
        nama="Tn. Rahasia Uji",
        lokasi="Plantar Pedis Dekstra",
    )
    await _upload_and_confirm(ac, "RM-9310", n_px=3277, visit_date="2026-10-01")
    v2 = await _upload_and_confirm(ac, "RM-9310", n_px=2294, visit_date="2026-10-15")

    assert v2["narrative_source"] == "llm"
    assert len(captured_bodies) == 1

    body = captured_bodies[0]
    contents = body["contents"]
    assert isinstance(contents, list) and len(contents) == 1
    parts = contents[0]["parts"]
    assert isinstance(parts, list) and len(parts) == 1
    assert set(parts[0].keys()) == {"text"}  # Tidak ada inlineData / fileData citra

    user_payload = json.loads(parts[0]["text"])
    assert set(user_payload.keys()) == {"A0", "A_t", "delta_A", "PAC", "trend_status"}
    assert user_payload == {
        "A0": 5.0,
        "A_t": 3.5,
        "delta_A": -1.5,
        "PAC": 30.0,
        "trend_status": "Tren Menurun (Area Luka Mengecil)",
    }

    serialized_body = json.dumps(body, ensure_ascii=False).lower()
    for pii_or_media in ("rm-9310", "rahasia", "plantar pedis", ".jpg", ".png", "base64"):
        assert pii_or_media not in serialized_body

    # Verifikasi narasi LLM terterima & ketiga templat fallback bebas diagnosis/obat/'membaik'/'sembuh'
    texts_to_audit = [
        v2["clinician_notes"],
        v2["patient_narrative"],
    ]
    for badge_case, vals in (
        ("menurun", (5.0, 3.5, -1.5, 30.0)),
        ("stabil", (5.0, 4.9, -0.1, 2.0)),
        ("meningkat", (5.0, 6.5, 1.5, -30.0)),
    ):
        c_fb, p_fb, src_fb = generate_fallback_narrative(*vals, badge_case)  # type: ignore[arg-type]
        assert src_fb == "template_fallback"
        texts_to_audit.extend([c_fb, p_fb])

    for txt in texts_to_audit:
        assert isinstance(txt, str)
        lowered = txt.lower().replace("bukan diagnosis medis", "")
        for banned in ("diagnosis", "resep", "obat", "antibiotik", "salep", "membaik", "sembuh"):
            assert banned not in lowered

    # Verifikasi penolakan end-to-end bila respons LLM simulasi menyisipkan kata terlarang
    forbidden_samples = [
        (
            "2026-10-20",
            "diagnosis",
            "Pasien menunjukkan diagnosis ulkus aktif (5,00% -> 3,50%, ΔA -1,50, PAC +30,00%). Estimasi foto memerlukan pemeriksaan dokter.",
        ),
        (
            "2026-10-21",
            "resep",
            "Perlu diberikan resep antibiotik tambahan (5,00% -> 3,50%, ΔA -1,50, PAC +30,00%). Estimasi foto memerlukan pemeriksaan dokter.",
        ),
        (
            "2026-10-22",
            "membaik",
            "Kondisi luka terus membaik dari 5,00% menjadi 3,50% (ΔA -1,50, PAC +30,00%). Estimasi foto memerlukan pemeriksaan dokter.",
        ),
        (
            "2026-10-23",
            "sembuh",
            "Luka dinilai hampir sembuh dari 5,00% ke 3,50% (ΔA -1,50, PAC +30,00%). Estimasi foto memerlukan pemeriksaan dokter.",
        ),
    ]
    for visit_date, banned_kw, bad_clinician in forbidden_samples:
        async def _bad_word_post(
            _self: httpx.AsyncClient,
            url: httpx.URL | str,
            *args: object,
            bad_text: str = bad_clinician,
            **kwargs: object,
        ) -> httpx.Response:
            if "generativelanguage.googleapis.com" not in str(url):
                return await next_post(_self, url, *args, **kwargs)  # type: ignore[arg-type]
            req = httpx.Request("POST", str(url))
            return httpx.Response(
                200,
                request=req,
                json=_gemini_json_envelope(
                    clinician_notes=bad_text,
                    patient_narrative=(
                        "Berdasarkan estimasi foto, area luka terlihat mengecil 30,00% dari 5,00% "
                        "menjadi 3,50%. Tetap konsultasi ke perawat atau dokter; bukan diagnosis medis."
                    ),
                ),
            )

        monkeypatch.setattr(httpx.AsyncClient, "post", _bad_word_post)
        caplog.clear()
        with caplog.at_level(logging.WARNING, logger="app.services.narrative"):
            res = await _upload_and_confirm(
                ac, "RM-9310", n_px=2294, visit_date=visit_date
            )
        assert res["narrative_source"] == "template_fallback"
        assert f"validator_rejected:kata_terlarang:clinician_notes:{banned_kw}" in caplog.text
