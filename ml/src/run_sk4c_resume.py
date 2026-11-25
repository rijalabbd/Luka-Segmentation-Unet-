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

OUT_DIR = Path("/work_sk4")
INPUTS_CSV = OUT_DIR / "sk4c_eval_inputs.csv"
RESULTS_CSV = OUT_DIR / "sk4c_eval_results.csv"

RESULT_FIELDS = [
    "call_id",
    "attempt",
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

PACE_SECONDS = 6.5
BACKOFF_429_SECONDS = 90.0
MAX_ATTEMPTS_PER_ITEM = 3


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


def _save_rows(rows: list[dict[str, Any]]) -> None:
    with RESULTS_CSV.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=RESULT_FIELDS)
        w.writeheader()
        w.writerows(rows)


def _load_existing_rows() -> list[dict[str, Any]]:
    if not RESULTS_CSV.exists():
        return []
    with RESULTS_CSV.open("r", encoding="utf-8") as f:
        loaded = list(csv.DictReader(f))
    normalized: list[dict[str, Any]] = []
    for row in loaded:
        item = {col: row.get(col, "") for col in RESULT_FIELDS}
        if not item["attempt"]:
            item["attempt"] = "1"
        normalized.append(item)
    return normalized


async def main() -> None:
    api_key = settings.gemini_api_key.strip()
    if not api_key:
        raise RuntimeError("GEMINI_API_KEY tidak tersedia pada environment/.env.")

    pairs = list(csv.DictReader(INPUTS_CSV.open("r", encoding="utf-8")))
    rows = _load_existing_rows()
    _save_rows(rows)

    completed_keys: set[tuple[str, str]] = {
        (r["kondisi"], r["pasangan"])
        for r in rows
        if r["kategori_alasan"] != "http_429"
    }
    attempt_counts: dict[tuple[str, str], int] = {}
    for r in rows:
        k = (r["kondisi"], r["pasangan"])
        attempt_counts[k] = max(attempt_counts.get(k, 0), int(r["attempt"]))

    # Bangun antrean tetap: pasangan 1..19 (A lalu B per pasangan), lalu pasangan 1..19 kondisi C
    queue: list[tuple[str, dict[str, str], str, str]] = []
    for pair in pairs:
        for kondisi, prompt_ver in (("A", "v1"), ("B", "v2")):
            if (kondisi, pair["pair_id"]) not in completed_keys:
                queue.append((kondisi, pair, "gemini-3.5-flash-lite", prompt_ver))
    for pair in pairs:
        if ("C", pair["pair_id"]) not in completed_keys:
            queue.append(("C", pair, "gemini-3.5-flash", "v2"))

    logger = logging.getLogger("app.services.narrative")
    capture = _EvalLogCapture()
    logger.addHandler(capture)

    next_call_id = max([int(r["call_id"]) for r in rows], default=0) + 1
    stop_reason: str | None = None
    last_call_ts: float | None = None
    c_attempted = False

    try:
        idx = 0
        while idx < len(queue):
            kondisi, pair, model_name, prompt_ver = queue[idx]
            if kondisi == "C" and not c_attempted:
                c_attempted = True

            # Jeda minimal antarpanggilan
            if last_call_ts is not None:
                elapsed = time.monotonic() - last_call_ts
                if elapsed < PACE_SECONDS:
                    await asyncio.sleep(PACE_SECONDS - elapsed)
            else:
                await asyncio.sleep(PACE_SECONDS)

            key = (kondisi, pair["pair_id"])
            attempt = attempt_counts.get(key, 0) + 1
            attempt_counts[key] = attempt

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
                badge=pair["badge"],  # type: ignore[arg-type]
                trend_status=pair["trend_status"],
                unit="%",
            )
            lat_ms = (time.perf_counter() - t0) * 1000.0
            last_call_ts = time.monotonic()
            alasan = "" if source == "llm" else capture.reason

            rows.append(
                {
                    "call_id": next_call_id,
                    "attempt": attempt,
                    "kondisi": kondisi,
                    "pasangan": pair["pair_id"],
                    "model": model_name,
                    "prompt_version": prompt_ver,
                    "timestamp_utc": call_utc,
                    "latensi_ms": f"{lat_ms:.2f}",
                    "narrative_source": source,
                    "kategori_alasan": alasan,
                    "teks_narasi_klinisi": c_text,
                    "teks_narasi_pasien": p_text,
                    "teks_ditolak_klinisi": capture.rejected_clinician,
                    "teks_ditolak_pasien": capture.rejected_patient,
                    "fabrikasi": "",
                    "negasi": "",
                    "kausalitas": "",
                    "omisi": "",
                    "catatan": "",
                }
            )
            _save_rows(rows)
            next_call_id += 1

            if alasan == "http_429":
                if attempt >= MAX_ATTEMPTS_PER_ITEM:
                    stop_reason = f"quota_exhausted_http_429:{kondisi}:{pair['pair_id']}:attempt={attempt}"
                    break
                print(
                    f"[429] {kondisi} {pair['pair_id']} attempt={attempt} -> tidur {BACKOFF_429_SECONDS}s",
                    flush=True,
                )
                await asyncio.sleep(BACKOFF_429_SECONDS)
                last_call_ts = time.monotonic()
                continue

            print(
                f"[{next_call_id - 1}] {kondisi} {pair['pair_id']} a={attempt} -> {source} ({alasan or 'ok'}) {lat_ms:.0f}ms",
                flush=True,
            )
            idx += 1
    finally:
        logger.removeHandler(capture)

    print(
        json.dumps(
            {
                "total_rows": len(rows),
                "stop_reason": stop_reason,
                "finished_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            },
            ensure_ascii=False,
        )
    )


if __name__ == "__main__":
    asyncio.run(main())
