import hashlib
import json

import httpx
import pytest

from app.core.config import Settings, settings
from app.services.narrative import (
    PROMPT_V1,
    PROMPT_V2,
    SYSTEM_PROMPT_TABEL_3_4,
    build_gemini_user_prompt,
    get_system_prompt,
    request_gemini_api,
    validate_narrative_output,
)

EXPECTED_PROMPT_V1_SHA256 = (
    "1bd66c4cb02cd1b9567c239d9d7e15327a1c5eae25ffc155642e5a56d8d26017"
)


def test_prompt_v1_hash_unchanged_and_default_is_v1(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Hash PROMPT_V1 harus identik byte-per-byte dan default GEMINI_PROMPT_VERSION tetap v1."""
    assert PROMPT_V1 == SYSTEM_PROMPT_TABEL_3_4
    actual_sha = hashlib.sha256(PROMPT_V1.encode("utf-8")).hexdigest()
    assert actual_sha == EXPECTED_PROMPT_V1_SHA256

    monkeypatch.delenv("GEMINI_PROMPT_VERSION", raising=False)
    fresh = Settings(_env_file=None)
    assert fresh.gemini_prompt_version == "v1"


def test_prompt_v2_contains_audit_additions_and_valid_few_shots() -> None:
    """PROMPT_V2 memuat seluruh instruksi eksplisit tambahan dan 3 contoh few-shot yang lolos validator."""
    required_clauses = [
        "mm",
        "meter",
        "inci",
        "hanya `T₁` dan `A₀`",
        "TANPA spasi",
        "kata berlawanan",
        "stabil",
        "konsultasi",
        "8,00%",
        "6,00%",
        "7,76%",
        "6,40%",
        "8,96%",
    ]
    for clause in required_clauses:
        assert clause in PROMPT_V2, f"Klausul '{clause}' tidak ditemukan di PROMPT_V2"

    # Ekstrak dan validasi ketiga contoh JSON few-shot pada PROMPT_V2
    few_shot_cases = [
        (8.00, 6.00, -2.00, 25.00, "menurun"),
        (8.00, 7.76, -0.24, 3.00, "stabil"),
        (6.40, 8.96, 2.56, -40.00, "meningkat"),
    ]
    json_lines = [line.strip() for line in PROMPT_V2.splitlines() if line.strip().startswith('{"clinician_notes":')]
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
        assert ok, f"Few-shot {badge} gagal validator: {reason}"


@pytest.mark.asyncio
async def test_prompt_versions_switch_system_instruction_and_preserve_five_field_payload(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Untuk v1 dan v2, payload user ke Gemini tetap tepat 5 field tanpa PII, sementara systemInstruction mengikuti versi."""
    monkeypatch.setattr(settings, "gemini_api_key", "")
    captured: list[dict[str, object]] = []

    async def _fake_post(
        _self: httpx.AsyncClient,
        url: httpx.URL | str,
        *args: object,
        **kwargs: object,
    ) -> httpx.Response:
        body = kwargs.get("json")
        assert isinstance(body, dict)
        captured.append(body)
        req = httpx.Request("POST", str(url))
        return httpx.Response(
            200,
            request=req,
            json={
                "candidates": [
                    {
                        "content": {
                            "parts": [
                                {"text": '{"clinician_notes": "ok", "patient_narrative": "ok"}'}
                            ]
                        }
                    }
                ]
            },
        )

    monkeypatch.setattr(httpx.AsyncClient, "post", _fake_post)
    user_payload = build_gemini_user_prompt(
        5.00, 3.50, -1.50, 30.0, "Tren Menurun (Area Luka Mengecil)"
    )

    for version, expected_prompt in (("v1", PROMPT_V1), ("v2", PROMPT_V2)):
        monkeypatch.setattr(settings, "gemini_prompt_version", version)
        assert get_system_prompt() == expected_prompt
        await request_gemini_api(
            user_payload=user_payload,
            api_key="dummy-sk4c-key",
            model="gemini-3.5-flash-lite",
            timeout_seconds=10.0,
        )

    assert len(captured) == 2
    for idx, expected_prompt in enumerate((PROMPT_V1, PROMPT_V2)):
        body = captured[idx]
        sys_inst = body["systemInstruction"]
        assert sys_inst["parts"][0]["text"] == expected_prompt  # type: ignore[index]

        contents = body["contents"]
        assert isinstance(contents, list) and len(contents) == 1
        parts = contents[0]["parts"]
        assert len(parts) == 1 and set(parts[0].keys()) == {"text"}
        sent_user = json.loads(parts[0]["text"])
        assert set(sent_user.keys()) == {"A0", "A_t", "delta_A", "PAC", "trend_status"}
        assert sent_user == {
            "A0": 5.0,
            "A_t": 3.5,
            "delta_A": -1.5,
            "PAC": 30.0,
            "trend_status": "Tren Menurun (Area Luka Mengecil)",
        }
