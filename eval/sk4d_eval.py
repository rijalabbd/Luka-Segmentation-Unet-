import argparse
import csv
import json
import os
from pathlib import Path
import sys
import time

import httpx

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "backend"))

from app.services.narrative import (  # noqa: E402
    PROMPT_V2,
    build_gemini_user_prompt,
    validate_narrative_output,
)

BASE_URL = "https://weizerouter.web.id/v1/chat/completions"
MODELS_URL = "https://weizerouter.web.id/v1/models"
MODELS = ("claude-sonnet-5.5", "wz/deepseek-v4-flash", "wz/qwen3.8-flash")
PILOT_PAIR_IDS = ("P10T_1->P10T_2", "P10T_1->P10T_5", "P22T_1->P22T_2")
INPUTS_CSV = REPO_ROOT / "ml" / "experiments" / "sk4" / "sk4c_eval_inputs.csv"
SK4_DIR = REPO_ROOT / "ml" / "experiments" / "sk4"

CSV_FIELDS = [
    "model",
    "patient",
    "pair",
    "status_tren",
    "jawaban_mentah",
    "lolos_validator",
    "alasan_tolak",
    "kategori_gagal",
    "latensi_ms",
    "token_masuk",
    "token_keluar",
    "reasoning_tokens",
]


def _extract_choice_text(resp_json: dict) -> str:
    choices = resp_json.get("choices")
    if not isinstance(choices, list) or not choices:
        raise ValueError("missing choices")
    msg = choices[0].get("message")
    if not isinstance(msg, dict):
        raise ValueError("missing message")
    content = msg.get("content")
    if not isinstance(content, str) or not content.strip():
        raise ValueError("empty content")
    return content


def _save_outputs(out_csv: Path, out_jsonl: Path, csv_rows: list[dict], jsonl_rows: list[dict]) -> None:
    out_csv.parent.mkdir(parents=True, exist_ok=True)
    with out_csv.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=CSV_FIELDS)
        w.writeheader()
        w.writerows(csv_rows)
    with out_jsonl.open("w", encoding="utf-8") as f:
        for item in jsonl_rows:
            f.write(json.dumps(item, ensure_ascii=False) + "\n")


def _fetch_catalog(client: httpx.Client, headers: dict[str, str]) -> dict[str, dict]:
    resp = client.get(MODELS_URL, headers=headers)
    resp.raise_for_status()
    payload = resp.json()
    items = payload.get("data", []) if isinstance(payload, dict) else payload
    return {m["id"]: m for m in items if isinstance(m, dict) and m.get("id")}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--pilot", action="store_true", help="Jalankan Tahap 1 pilot (3 pasangan)")
    parser.add_argument("--models", default="", help="Daftar ID model dipisah koma")
    parser.add_argument("--out-prefix", default="", help="Prefix nama berkas keluaran di ml/experiments/sk4/")
    parser.add_argument("--extra-json", default="{}", help="JSON dict parameter tambahan untuk semua model")
    parser.add_argument("--model-extra-json", default="{}", help="JSON dict {model_id: {param...}} per model")
    args = parser.parse_args()

    extra_all = json.loads(args.extra_json)
    extra_per_model = json.loads(args.model_extra_json)
    target_models = tuple(m.strip() for m in args.models.split(",") if m.strip()) if args.models else MODELS

    api_key = os.environ.get("WEIZE_API_KEY", "").strip()
    if not api_key:
        print("ERROR: env WEIZE_API_KEY kosong. Set WEIZE_API_KEY sebelum menjalankan skrip.", file=sys.stderr)
        return 1

    all_pairs = list(csv.DictReader(INPUTS_CSV.open("r", encoding="utf-8")))
    assert len(all_pairs) == 19, f"Harus 19 pasangan, ditemukan {len(all_pairs)}"
    if args.pilot:
        pairs = [p for p in all_pairs if p["pair_id"] in PILOT_PAIR_IDS]
        assert len(pairs) == 3, f"Pilot harus 3 pasangan, ditemukan {len(pairs)}"
        prefix = args.out_prefix or "sk4d_pilot"
    else:
        pairs = all_pairs
        prefix = args.out_prefix or "sk4d"
    out_csv = SK4_DIR / f"{prefix}_results.csv"
    out_jsonl = SK4_DIR / f"{prefix}_raw.jsonl"

    probe_payload = build_gemini_user_prompt(5.0, 3.5, -1.5, 30.0, "Tren Menurun (Area Luka Mengecil)")
    assert set(probe_payload.keys()) == {"A0", "A_t", "delta_A", "PAC", "trend_status"}

    headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
    csv_rows: list[dict] = []
    jsonl_rows: list[dict] = []
    first_call = True

    with httpx.Client(timeout=10.0) as client:
        try:
            catalog = _fetch_catalog(client, headers)
        except Exception as exc:
            print(f"ERROR: gagal mengambil /v1/models: {exc}", file=sys.stderr)
            return 1

        meta_keys = ("product_tier", "multiplier", "public_multiplier", "reseller_multiplier", "reseller_only", "pricing")
        active_models: list[str] = []
        for model in target_models:
            meta = catalog.get(model)
            if meta is None:
                print(f"[CATALOG] {model}: TIDAK ADA di /v1/models -> dilewati", flush=True)
                continue
            brief = {k: meta.get(k) for k in meta_keys if k in meta}
            print(f"[CATALOG] {model}: ADA {json.dumps(brief, ensure_ascii=False)}", flush=True)
            active_models.append(model)

        for model in active_models:
            model_extra = {**extra_all, **extra_per_model.get(model, {})}
            for pair in pairs:
                if not first_call:
                    time.sleep(1.0)
                first_call = False

                a0 = float(pair["a0_pct"])
                at = float(pair["at_pct"])
                da = float(pair["delta_a_pp"])
                pac = float(pair["pac_pct"])
                badge = pair["badge"]
                trend_status = pair["trend_status"]

                user_payload = build_gemini_user_prompt(a0, at, da, pac, trend_status, unit="%")
                body = {
                    "model": model,
                    "messages": [
                        {"role": "system", "content": PROMPT_V2},
                        {"role": "user", "content": json.dumps(user_payload, ensure_ascii=False)},
                    ],
                    "temperature": 0.3,
                    "max_tokens": 800,
                    **model_extra,
                }

                jawaban_mentah = ""
                lolos = False
                alasan_tolak = ""
                kategori_gagal = ""
                tok_in: int | str = ""
                tok_out: int | str = ""
                tok_reason: int | str = ""
                raw_resp_obj: object = None
                stop_model = False

                t0 = time.perf_counter()
                try:
                    resp = client.post(BASE_URL, json=body, headers=headers)
                    lat_ms = round((time.perf_counter() - t0) * 1000.0, 2)
                    if resp.status_code == 429:
                        kategori_gagal = "429"
                        alasan_tolak = "http_429"
                        raw_resp_obj = resp.text[:500]
                        stop_model = True
                    elif resp.status_code != 200:
                        raw_txt = resp.text[:500]
                        lower_txt = raw_txt.lower()
                        if resp.status_code == 402 or "quota" in lower_txt or "rate limit" in lower_txt or "insufficient" in lower_txt:
                            kategori_gagal = "429"
                            stop_model = True
                        else:
                            kategori_gagal = "jaringan"
                            if resp.status_code in (400, 403, 404):
                                stop_model = True
                        alasan_tolak = f"http_{resp.status_code}"
                        raw_resp_obj = raw_txt
                    else:
                        raw_resp_obj = resp.json()
                        usage = raw_resp_obj.get("usage") if isinstance(raw_resp_obj, dict) else None
                        if isinstance(usage, dict):
                            tok_in = usage.get("prompt_tokens", "")
                            tok_out = usage.get("completion_tokens", "")
                            cd = usage.get("completion_tokens_details")
                            if isinstance(cd, dict) and cd.get("reasoning_tokens") is not None:
                                tok_reason = cd["reasoning_tokens"]
                        try:
                            jawaban_mentah = _extract_choice_text(raw_resp_obj)
                            parsed = json.loads(jawaban_mentah.strip())
                            if not isinstance(parsed, dict):
                                raise ValueError("JSON bukan objek")
                            ok, reason = validate_narrative_output(
                                clinician_notes=parsed.get("clinician_notes"),  # type: ignore[arg-type]
                                patient_narrative=parsed.get("patient_narrative"),  # type: ignore[arg-type]
                                a0=a0,
                                at=at,
                                delta_a=da,
                                pac=pac,
                                badge=badge,  # type: ignore[arg-type]
                                unit="%",
                            )
                            if ok:
                                lolos = True
                            else:
                                alasan_tolak = reason
                                kategori_gagal = "validator"
                        except (ValueError, json.JSONDecodeError, KeyError, TypeError) as exc:
                            kategori_gagal = "JSON rusak"
                            alasan_tolak = str(exc)[:180]
                except (httpx.TimeoutException, TimeoutError):
                    lat_ms = round((time.perf_counter() - t0) * 1000.0, 2)
                    kategori_gagal = "timeout"
                    alasan_tolak = "timeout_10s"
                except httpx.RequestError as exc:
                    lat_ms = round((time.perf_counter() - t0) * 1000.0, 2)
                    kategori_gagal = "jaringan"
                    alasan_tolak = f"request_error:{type(exc).__name__}"

                csv_rows.append(
                    {
                        "model": model,
                        "patient": pair["patient_id"],
                        "pair": pair["pair_id"],
                        "status_tren": badge,
                        "jawaban_mentah": jawaban_mentah,
                        "lolos_validator": lolos,
                        "alasan_tolak": alasan_tolak,
                        "kategori_gagal": kategori_gagal,
                        "latensi_ms": f"{lat_ms:.2f}",
                        "token_masuk": tok_in,
                        "token_keluar": tok_out,
                        "reasoning_tokens": tok_reason,
                    }
                )
                jsonl_rows.append(
                    {
                        "model": model,
                        "patient": pair["patient_id"],
                        "pair": pair["pair_id"],
                        "status_tren": badge,
                        "latensi_ms": lat_ms,
                        "lolos_validator": lolos,
                        "kategori_gagal": kategori_gagal,
                        "alasan_tolak": alasan_tolak,
                        "token_masuk": tok_in,
                        "token_keluar": tok_out,
                        "reasoning_tokens": tok_reason,
                        "user_payload": user_payload,
                        "raw_response": raw_resp_obj,
                    }
                )
                _save_outputs(out_csv, out_jsonl, csv_rows, jsonl_rows)
                print(
                    f"[{len(csv_rows)}] {model} {pair['pair_id']} -> lolos={lolos} fail={kategori_gagal or 'ok'} ({alasan_tolak or '-'}) {lat_ms:.0f}ms",
                    flush=True,
                )
                if stop_model:
                    print(f"[STOP_MODEL] {model} dihentikan karena {kategori_gagal} ({alasan_tolak})", flush=True)
                    break

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
