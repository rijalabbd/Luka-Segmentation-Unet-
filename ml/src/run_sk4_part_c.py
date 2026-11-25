import argparse
import asyncio
import csv
from datetime import datetime, timezone
import json
import logging
import os
from pathlib import Path
import time
from typing import Any

import httpx

from app.core.config import settings
from app.services.narrative import generate_longitudinal_narrative

OUT_DIR = Path("/work_sk4")


class _StructuredReasonHandler(logging.Handler):
    def __init__(self) -> None:
        super().__init__(level=logging.WARNING)
        self.raw_reasons: list[str] = []

    def emit(self, record: logging.LogRecord) -> None:
        msg = record.getMessage()
        if "reason=" in msg:
            after = msg.split("reason=", 1)[1].split()[0]
            self.raw_reasons.append(after)
        else:
            self.raw_reasons.append(msg)


def _categorize_reason(raw_reasons: list[str], source: str) -> str:
    if source == "llm":
        return ""
    if not raw_reasons:
        return "unknown"
    r = raw_reasons[-1]
    if r == "timeout":
        return "timeout"
    if r.startswith("http_error:"):
        code = r.split(":", 1)[1]
        if code == "503":
            return "http_503"
        if code == "429":
            return "http_429"
        if code.startswith("4"):
            return f"http_4xx_lain:{code}"
        return f"http_error:{code}"
    if r == "invalid_json":
        return "json_rusak"
    if r.startswith("validator_rejected:"):
        return r
    return r


async def _probe_model(model_name: str, api_key: str) -> dict[str, Any]:
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model_name}:generateContent"
    body: dict[str, Any] = {
        "contents": [{"role": "user", "parts": [{"text": "Balas 1 kata: OK"}]}],
        "generationConfig": {
            "temperature": settings.gemini_temperature,
            "maxOutputTokens": 16,
        },
    }
    headers = {"Content-Type": "application/json", "x-goog-api-key": api_key}
    t0 = time.perf_counter()
    try:
        async with httpx.AsyncClient(timeout=settings.gemini_timeout_seconds) as client:
            resp = await client.post(url, json=body, headers=headers)
        lat_ms = round((time.perf_counter() - t0) * 1000.0, 2)
        err_msg = ""
        if resp.status_code != 200:
            try:
                err_msg = resp.json().get("error", {}).get("message", resp.text[:300])
            except Exception:
                err_msg = resp.text[:300]
        return {
            "probe_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "model": model_name,
            "http_status": resp.status_code,
            "latency_ms": lat_ms,
            "callable": resp.status_code == 200,
            "message": err_msg,
        }
    except Exception as exc:
        lat_ms = round((time.perf_counter() - t0) * 1000.0, 2)
        return {
            "probe_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "model": model_name,
            "http_status": type(exc).__name__,
            "latency_ms": lat_ms,
            "callable": False,
            "message": str(exc)[:300],
        }


async def _run_batch(batch_num: int, latency_out: str, narrative_out: str) -> dict[str, Any]:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    api_key = settings.gemini_api_key.strip()
    if not api_key:
        raise RuntimeError("GEMINI_API_KEY tidak tersedia pada environment/.env.")

    model_name = os.environ.get("GEMINI_MODEL", settings.gemini_model).strip() or settings.gemini_model
    settings.gemini_model = model_name

    logger = logging.getLogger("app.services.narrative")
    handler = _StructuredReasonHandler()
    logger.addHandler(handler)

    cases = [
        ("K4_menurun", 5.00, 3.50, -1.50, 30.0, "menurun", "Tren Menurun (Area Luka Mengecil)"),
        ("K5_stabil", 5.00, 4.90, -0.10, 2.0, "stabil", "Tren Stabil (Perubahan Minimal)"),
        ("K6_meningkat", 5.00, 6.50, 1.50, -30.0, "meningkat", "Tren Meningkat (Area Luka Membesar)"),
    ]

    start_utc = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    latency_rows: list[list[Any]] = []
    narrative_rows: list[list[Any]] = []
    call_idx = 0
    stop_reason: str | None = None

    try:
        for rep in range(1, 6):
            if stop_reason:
                break
            for skenario, a0, at, da, pac, badge, trend_label in cases:
                if call_idx >= 15:
                    break
                call_idx += 1
                handler.raw_reasons.clear()
                call_utc = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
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
                alasan = _categorize_reason(handler.raw_reasons, source)
                latency_rows.append(
                    [call_idx, batch_num, model_name, skenario, rep, call_utc, f"{lat_ms:.2f}", source, alasan]
                )
                narrative_rows.append(
                    [
                        f"B{batch_num}_{skenario.upper()}_R{rep}_KLINISI",
                        batch_num,
                        model_name,
                        skenario,
                        rep,
                        call_utc,
                        source,
                        c_text,
                        "",
                        "",
                        "",
                        "",
                        "",
                    ]
                )
                narrative_rows.append(
                    [
                        f"B{batch_num}_{skenario.upper()}_R{rep}_PASIEN",
                        batch_num,
                        model_name,
                        skenario,
                        rep,
                        call_utc,
                        source,
                        p_text,
                        "",
                        "",
                        "",
                        "",
                        "",
                    ]
                )
                if alasan == "http_429":
                    stop_reason = "http_429"
                    break
    finally:
        logger.removeHandler(handler)

    end_utc = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    with (OUT_DIR / latency_out).open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(
            [
                "call_id",
                "batch",
                "model",
                "skenario",
                "ulangan",
                "timestamp_utc",
                "latensi_ms",
                "narrative_source",
                "kategori_alasan",
            ]
        )
        w.writerows(latency_rows)

    with (OUT_DIR / narrative_out).open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(
            [
                "id_contoh",
                "batch",
                "model",
                "skenario",
                "ulangan",
                "timestamp_utc",
                "sumber",
                "teks",
                "fabrikasi",
                "negasi",
                "kausalitas",
                "omisi",
                "catatan",
            ]
        )
        w.writerows(narrative_rows)

    llm_count = sum(1 for r in latency_rows if r[7] == "llm")
    return {
        "batch": batch_num,
        "model": model_name,
        "temperature": settings.gemini_temperature,
        "max_output_tokens": settings.gemini_max_output_tokens,
        "timeout_seconds": settings.gemini_timeout_seconds,
        "start_utc": start_utc,
        "end_utc": end_utc,
        "total_calls": len(latency_rows),
        "llm_count": llm_count,
        "fallback_count": len(latency_rows) - llm_count,
        "stop_reason": stop_reason,
    }


async def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--probe-only", action="store_true")
    parser.add_argument("--batch", type=int, default=1)
    parser.add_argument("--latency-out", default="sk4_gemini_latency.csv")
    parser.add_argument("--narrative-out", default="sk4_gemini_narrative.csv")
    args = parser.parse_args()

    api_key = settings.gemini_api_key.strip()
    if not api_key:
        raise RuntimeError("GEMINI_API_KEY tidak tersedia pada environment/.env.")
    model_name = os.environ.get("GEMINI_MODEL", settings.gemini_model).strip() or settings.gemini_model

    if args.probe_only:
        res = await _probe_model(model_name, api_key)
    else:
        res = await _run_batch(args.batch, args.latency_out, args.narrative_out)
    print(json.dumps(res, ensure_ascii=False))


if __name__ == "__main__":
    asyncio.run(main())
