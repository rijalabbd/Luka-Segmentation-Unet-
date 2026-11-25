import httpx
import pytest

from app.core.config import Settings, settings
from app.services.narrative import build_gemini_user_prompt, request_gemini_api


def test_default_gemini_model_is_flash_lite_and_limits_unchanged(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Default GEMINI_MODEL menjadi gemini-3.5-flash-lite tanpa mengubah timeout/temperature/token."""
    monkeypatch.delenv("GEMINI_MODEL", raising=False)
    monkeypatch.delenv("GEMINI_TEMPERATURE", raising=False)
    monkeypatch.delenv("GEMINI_MAX_OUTPUT_TOKENS", raising=False)
    monkeypatch.delenv("GEMINI_TIMEOUT_SECONDS", raising=False)

    fresh = Settings(_env_file=None)
    assert fresh.gemini_model == "gemini-3.5-flash-lite"
    assert fresh.gemini_temperature == 0.3
    assert fresh.gemini_max_output_tokens == 800
    assert fresh.gemini_timeout_seconds == 10.0


@pytest.mark.asyncio
async def test_flash_lite_omits_thinking_config_while_non_lite_keeps_it(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Payload model flash-lite tidak boleh memuat thinkingConfig, sedangkan model 3.5-flash tetap memuatnya."""
    monkeypatch.setattr(settings, "gemini_api_key", "")
    captured: list[tuple[str, dict[str, object]]] = []

    async def _fake_post(
        _self: httpx.AsyncClient,
        url: httpx.URL | str,
        *args: object,
        **kwargs: object,
    ) -> httpx.Response:
        body = kwargs.get("json")
        assert isinstance(body, dict)
        captured.append((str(url), body))
        req = httpx.Request("POST", str(url))
        return httpx.Response(
            200,
            request=req,
            json={
                "candidates": [
                    {
                        "content": {
                            "parts": [
                                {
                                    "text": '{"clinician_notes": "ok", "patient_narrative": "ok"}'
                                }
                            ]
                        }
                    }
                ]
            },
        )

    monkeypatch.setattr(httpx.AsyncClient, "post", _fake_post)
    payload = build_gemini_user_prompt(
        5.00, 3.50, -1.50, 30.0, "Tren Menurun (Area Luka Mengecil)"
    )

    await request_gemini_api(
        user_payload=payload,
        api_key="dummy-sk4b-key",
        model="gemini-3.5-flash-lite",
        timeout_seconds=10.0,
    )
    await request_gemini_api(
        user_payload=payload,
        api_key="dummy-sk4b-key",
        model="gemini-3.5-flash",
        timeout_seconds=10.0,
    )

    assert len(captured) == 2

    lite_url, lite_body = captured[0]
    assert "gemini-3.5-flash-lite" in lite_url
    lite_cfg = lite_body["generationConfig"]
    assert isinstance(lite_cfg, dict)
    assert "thinkingConfig" not in lite_cfg

    std_url, std_body = captured[1]
    assert "gemini-3.5-flash:" in std_url
    std_cfg = std_body["generationConfig"]
    assert isinstance(std_cfg, dict)
    assert std_cfg["thinkingConfig"] == {"thinkingBudget": 0}
