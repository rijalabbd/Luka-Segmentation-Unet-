import json

import httpx
import pytest

from app.core.config import Settings, settings
from app.services.narrative import (
    PROMPT_V2_NARATIF,
    generate_longitudinal_narrative,
    get_system_prompt,
    validate_narrative_output,
)

VALID_MENURUN = {
    "clinician_notes": (
        "Evaluasi longitudinal (T₁ → Tₜ) menunjukkan area luka terukur menurun dari 5,00% menjadi 3,50% "
        "dengan selisih ΔA: -1,50 poin persentase dan nilai PAC: +30,00%. "
        "Temuan ini mengindikasikan penyusutan permukaan luka yang terukur jelas dibandingkan pengukuran awal, "
        "namun tetap perlu ditinjau bersama konsistensi sudut serta jarak foto. "
        "Seluruh angka merupakan estimasi visual sistem berdasarkan foto, bukan diagnosis medis, "
        "sehingga memerlukan pemeriksaan langsung oleh perawat atau dokter."
    ),
    "patient_narrative": (
        "Halo, berdasarkan perbandingan foto luka Anda, ukuran area luka saat ini terdeteksi lebih kecil "
        "dibandingkan pemeriksaan awal dengan pengurangan sekitar 30,00%, sehingga luasnya kini 3,50% dari area foto. "
        "Tetap jaga kebersihan area luka dan lanjutkan jadwal kontrol rutin sesuai arahan perawat atau dokter Anda. "
        "Hasil ini merupakan estimasi visual sistem berdasarkan foto, bukan diagnosis medis; "
        "pemeriksaan langsung tetap diperlukan."
    ),
}

INVALID_OUTPUT = {
    "clinician_notes": "Luka sembuh total tanpa perlu periksa.",
    "patient_narrative": "Tenang saja, baik-baik saja.",
}


def _openai_ok(payload: dict[str, str], url: str) -> httpx.Response:
    req = httpx.Request("POST", url)
    return httpx.Response(
        200,
        request=req,
        json={"choices": [{"message": {"content": json.dumps(payload, ensure_ascii=False)}}]},
    )


def _gemini_ok(payload: dict[str, str], url: str) -> httpx.Response:
    req = httpx.Request("POST", url)
    return httpx.Response(
        200,
        request=req,
        json={
            "candidates": [
                {"content": {"parts": [{"text": json.dumps(payload, ensure_ascii=False)}]}}
            ]
        },
    )


def test_default_provider_settings_preserve_legacy_gemini(monkeypatch: pytest.MonkeyPatch) -> None:
    for var in (
        "LLM_PRIMARY_PROVIDER",
        "INFERWAY_API_KEY",
        "INFERWAY_MODEL",
        "INFERWAY_REASONING_EFFORT",
        "INFERWAY_MAX_OUTPUT_TOKENS",
        "INFERWAY_TIMEOUT_SECONDS",
        "GEMINI_PROMPT_VERSION",
    ):
        monkeypatch.delenv(var, raising=False)

    fresh = Settings(_env_file=None)
    assert fresh.llm_primary_provider == "gemini"
    assert fresh.inferway_api_key == ""
    assert fresh.inferway_model == "qwen/qwen4-35b-a3b"
    assert fresh.inferway_reasoning_effort == "none"
    assert fresh.inferway_max_output_tokens == 1600
    assert fresh.inferway_timeout_seconds == 8.0
    assert fresh.gemini_prompt_version == "v1"


def test_prompt_v2_naratif_few_shots_pass_validator() -> None:
    assert get_system_prompt("v2_naratif") == PROMPT_V2_NARATIF
    few_shot_cases = [
        (8.00, 6.00, -2.00, 25.00, "menurun"),
        (8.00, 7.76, -0.24, 3.00, "stabil"),
        (6.40, 8.96, 2.56, -40.00, "meningkat"),
    ]
    json_lines = [
        line.strip()
        for line in PROMPT_V2_NARATIF.splitlines()
        if line.strip().startswith('{"clinician_notes":')
    ]
    assert len(json_lines) == 3

    for line, (a0, at, da, pac, badge) in zip(json_lines, few_shot_cases, strict=True):
        parsed = json.loads(line)
        ok, reason = validate_narrative_output(
            clinician_notes=parsed["clinician_notes"],
            patient_narrative=parsed["patient_narrative"],
            a0=a0,
            at=at,
            delta_a=da,
            pac=pac,
            badge=badge,  # type: ignore[arg-type]
            unit="%",
        )
        assert ok, f"Few-shot v2_naratif {badge} gagal validator: {reason}"


@pytest.mark.asyncio
async def test_primary_inferway_happy_path_skips_gemini(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "llm_primary_provider", "inferway")
    monkeypatch.setattr(settings, "inferway_api_key", "dummy-inferway-key")
    monkeypatch.setattr(settings, "gemini_api_key", "dummy-gemini-key")
    monkeypatch.setattr(settings, "gemini_prompt_version", "v2_naratif")

    called: list[tuple[str, dict[str, object]]] = []

    async def _fake_post(
        _self: httpx.AsyncClient, url: httpx.URL | str, *args: object, **kwargs: object
    ) -> httpx.Response:
        body = kwargs["json"]
        assert isinstance(body, dict)
        called.append((str(url), body))
        return _openai_ok(VALID_MENURUN, str(url))

    monkeypatch.setattr(httpx.AsyncClient, "post", _fake_post)

    c_notes, p_narr, src = await generate_longitudinal_narrative(
        5.00, 3.50, -1.50, 30.00, "menurun", "Tren Menurun (Area Luka Mengecil)"
    )
    assert src == "llm"
    assert "30,00%" in c_notes and "30,00%" in p_narr
    assert len(called) == 1
    url, body = called[0]
    assert "inferway.ai/v1/chat/completions" in url
    assert body["reasoning_effort"] == "none"
    assert body["max_tokens"] == settings.inferway_max_output_tokens
    msgs = body["messages"]
    assert isinstance(msgs, list)
    assert msgs[0]["content"] == PROMPT_V2_NARATIF
    assert set(json.loads(msgs[1]["content"]).keys()) == {
        "A0",
        "A_t",
        "delta_A",
        "PAC",
        "trend_status",
    }


@pytest.mark.asyncio
@pytest.mark.parametrize("fail_mode", ["timeout", "http_402", "invalid_json", "validator_rejected"])
async def test_inferway_failure_falls_back_to_gemini(
    monkeypatch: pytest.MonkeyPatch, fail_mode: str
) -> None:
    monkeypatch.setattr(settings, "llm_primary_provider", "inferway")
    monkeypatch.setattr(settings, "inferway_api_key", "dummy-inferway-key")
    monkeypatch.setattr(settings, "gemini_api_key", "dummy-gemini-key")
    monkeypatch.setattr(settings, "gemini_prompt_version", "v2_naratif")

    urls: list[str] = []

    async def _fake_post(
        _self: httpx.AsyncClient, url: httpx.URL | str, *args: object, **kwargs: object
    ) -> httpx.Response:
        surl = str(url)
        urls.append(surl)
        if "inferway.ai" in surl:
            req = httpx.Request("POST", surl)
            if fail_mode == "timeout":
                raise httpx.ReadTimeout("timeout", request=req)
            if fail_mode == "http_402":
                return httpx.Response(402, request=req, json={"error": "payment_required"})
            if fail_mode == "invalid_json":
                return httpx.Response(
                    200, request=req, json={"choices": [{"message": {"content": "{broken"}}]}
                )
            return _openai_ok(INVALID_OUTPUT, surl)
        return _gemini_ok(VALID_MENURUN, surl)

    monkeypatch.setattr(httpx.AsyncClient, "post", _fake_post)

    _, _, src = await generate_longitudinal_narrative(
        5.00, 3.50, -1.50, 30.00, "menurun", "Tren Menurun (Area Luka Mengecil)"
    )
    assert src == "llm"
    assert len(urls) == 2
    assert "inferway.ai" in urls[0]
    assert "generativelanguage.googleapis.com" in urls[1]


@pytest.mark.asyncio
async def test_both_providers_fail_falls_back_to_local_template(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(settings, "llm_primary_provider", "inferway")
    monkeypatch.setattr(settings, "inferway_api_key", "dummy-inferway-key")
    monkeypatch.setattr(settings, "gemini_api_key", "dummy-gemini-key")

    async def _fake_post(
        _self: httpx.AsyncClient, url: httpx.URL | str, *args: object, **kwargs: object
    ) -> httpx.Response:
        req = httpx.Request("POST", str(url))
        return httpx.Response(503, request=req, json={"error": "unavailable"})

    monkeypatch.setattr(httpx.AsyncClient, "post", _fake_post)

    c_notes, p_narr, src = await generate_longitudinal_narrative(
        5.00, 3.50, -1.50, 30.00, "menurun", "Tren Menurun (Area Luka Mengecil)"
    )
    assert src == "template_fallback"
    assert "Evaluasi Longitudinal (T₁ → Tₜ):" in c_notes
    assert "30,00%" in p_narr


@pytest.mark.asyncio
async def test_legacy_gemini_only_when_inferway_key_empty(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(settings, "llm_primary_provider", "gemini")
    monkeypatch.setattr(settings, "inferway_api_key", "")
    monkeypatch.setattr(settings, "gemini_api_key", "dummy-gemini-key")

    urls: list[str] = []

    async def _fake_post(
        _self: httpx.AsyncClient, url: httpx.URL | str, *args: object, **kwargs: object
    ) -> httpx.Response:
        urls.append(str(url))
        return _gemini_ok(VALID_MENURUN, str(url))

    monkeypatch.setattr(httpx.AsyncClient, "post", _fake_post)

    _, _, src = await generate_longitudinal_narrative(
        5.00, 3.50, -1.50, 30.00, "menurun", "Tren Menurun (Area Luka Mengecil)"
    )
    assert src == "llm"
    assert len(urls) == 1
    assert "generativelanguage.googleapis.com" in urls[0]
