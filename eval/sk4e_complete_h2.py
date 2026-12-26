import csv
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import sys
import time

import httpx

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "eval"))
sys.path.insert(0, str(REPO_ROOT / "backend"))

from app.services.narrative import generate_fallback_narrative  # noqa: E402
import sk4e_hybrid as h  # noqa: E402

EXPECTED_PROMPT_PREFIX = "f2ef2805"
EXPECTED_FEWSHOT_PREFIX = "9c0b76dd"
ATTEMPT1_CSV = h.SK4_DIR / "sk4e_gemini_results.csv"
OUT_CSV = h.SK4_DIR / "sk4e_h2_complete_results.csv"
OUT_JSONL = h.SK4_DIR / "sk4e_h2_complete_raw.jsonl"
REVIEW_ADD_CSV = h.SK4_DIR / "sk4e_manual_review_tambahan.csv"

NEW_SYNTHETIC_STABIL = [
    {"urutan": "25", "shuffle_seed": "2026", "pair_id": "SYN_STAB_6", "patient_id": "Synth_S6", "baseline_id": "S6T_1", "visit_id": "S6T_2", "a0_pct": "4.8", "at_pct": "4.95", "delta_a_pp": "0.15", "pac_pct": "-3.13", "badge": "stabil", "trend_status": "Tren Stabil (Perubahan Minimal)", "sintetis": "True"},
    {"urutan": "26", "shuffle_seed": "2026", "pair_id": "SYN_STAB_7", "patient_id": "Synth_S7", "baseline_id": "S7T_1", "visit_id": "S7T_2", "a0_pct": "12.0", "at_pct": "11.64", "delta_a_pp": "-0.36", "pac_pct": "3.0", "badge": "stabil", "trend_status": "Tren Stabil (Perubahan Minimal)", "sintetis": "True"},
    {"urutan": "27", "shuffle_seed": "2026", "pair_id": "SYN_STAB_8", "patient_id": "Synth_S8", "baseline_id": "S8T_1", "visit_id": "S8T_2", "a0_pct": "24.0", "at_pct": "23.28", "delta_a_pp": "-0.72", "pac_pct": "3.0", "badge": "stabil", "trend_status": "Tren Stabil (Perubahan Minimal)", "sintetis": "True"},
    {"urutan": "28", "shuffle_seed": "2026", "pair_id": "SYN_STAB_9", "patient_id": "Synth_S9", "baseline_id": "S9T_1", "visit_id": "S9T_2", "a0_pct": "8.5", "at_pct": "8.84", "delta_a_pp": "0.34", "pac_pct": "-4.0", "badge": "stabil", "trend_status": "Tren Stabil (Perubahan Minimal)", "sintetis": "True"},
    {"urutan": "29", "shuffle_seed": "2026", "pair_id": "SYN_STAB_10", "patient_id": "Synth_S10", "baseline_id": "S10T_1", "visit_id": "S10T_2", "a0_pct": "1.8", "at_pct": "1.75", "delta_a_pp": "-0.05", "pac_pct": "2.78", "badge": "stabil", "trend_status": "Tren Stabil (Perubahan Minimal)", "sintetis": "True"},
]

CSV_FIELDS = ["attempt", "timestamp_utc"] + h.CSV_FIELDS


def main() -> int:
    h._self_test_examples()
    h2_sha, ex_sha = h._prompt_hashes()["H2_t03"]
    if not h2_sha.startswith(EXPECTED_PROMPT_PREFIX) or not ex_sha.startswith(EXPECTED_FEWSHOT_PREFIX):
        print(f"ERROR: Hash mismatch! prompt={h2_sha}, fewshot={ex_sha}", file=sys.stderr)
        return 2
    print(f"HASH_OK: prompt={h2_sha[:12]}... fewshot={ex_sha[:12]}...", flush=True)

    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not api_key:
        print("ERROR: GEMINI_API_KEY kosong di env.", file=sys.stderr)
        return 1

    # Load exact 10 missing H2_t03 cases from attempt=1 without overwriting attempt=1
    a1_rows = list(csv.DictReader(ATTEMPT1_CSV.open("r", encoding="utf-8")))
    missing_ids = [r["pair"] for r in a1_rows if r["kondisi"] == "H2_t03" and r["jawaban_mentah"] == ""]
    assert len(missing_ids) == 10, f"Harus 10 kasus H2_t03 hilang, ditemukan {len(missing_ids)}"

    by_id = {c["pair_id"]: c for c in h.build_shuffled_cases(h.SHUFFLE_SEED)}
    queue = [(2, by_id[pid]) for pid in missing_ids] + [(1, c) for c in NEW_SYNTHETIC_STABIL]

    headers = {"Content-Type": "application/json", "x-goog-api-key": api_key}
    out_rows: list[dict] = []
    out_jsonl: list[dict] = []
    consec_503 = 0

    with httpx.Client(timeout=10.0) as client:
        for idx, (attempt, case) in enumerate(queue):
            if idx > 0:
                time.sleep(1.0)
            a0, at = float(case["a0_pct"]), float(case["at_pct"])
            da, pac = float(case["delta_a_pp"]), float(case["pac_pct"])
            badge, trend_status = case["badge"], case["trend_status"]
            is_real = case["sintetis"] == "False"
            facts = h.render_facts(a0, at, da, pac, trend_status)
            user_payload = h._user_payload_for(trend_status, badge)
            body = h.build_gemini_request_body(h.PROMPT_H2, user_payload, 0.3)

            jawaban_mentah, c_final, p_final = "", "", ""
            lolos_lama: bool | str = "" if not is_real else False
            alasan_lama, lolos_v3, alasan_v3 = "", False, ""
            kategori_gagal, nav_source, err_num = "", "template_fallback", "-"
            tok_in: int | str = ""
            tok_out: int | str = ""
            raw_resp_obj: object = None
            stop_now = False
            ts_utc = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

            t0 = time.perf_counter()
            try:
                resp = client.post(h.GEMINI_URL, json=body, headers=headers)
                lat_ms = round((time.perf_counter() - t0) * 1000.0, 2)
                if resp.status_code == 429 or "quota" in resp.text.lower():
                    kategori_gagal, alasan_v3 = "429", f"http_{resp.status_code}"
                    if is_real:
                        alasan_lama = alasan_v3
                    raw_resp_obj = resp.text[:500]
                    stop_now = True
                elif resp.status_code != 200:
                    kategori_gagal, alasan_v3 = "jaringan", f"http_{resp.status_code}"
                    if is_real:
                        alasan_lama = alasan_v3
                    raw_resp_obj = resp.text[:500]
                    consec_503 = consec_503 + 1 if resp.status_code == 503 else 0
                    if consec_503 >= 5:
                        stop_now = True
                else:
                    consec_503 = 0
                    raw_resp_obj = resp.json()
                    um = raw_resp_obj.get("usageMetadata") if isinstance(raw_resp_obj, dict) else None
                    if isinstance(um, dict):
                        tok_in, tok_out = um.get("promptTokenCount", ""), um.get("candidatesTokenCount", "")
                    try:
                        cands = raw_resp_obj.get("candidates") or []
                        content = (((cands[0].get("content") or {}).get("parts") or [{}])[0].get("text", "")) if cands else ""
                        if not isinstance(content, str) or not content.strip():
                            raise ValueError("empty content")
                        jawaban_mentah = content
                        parsed = json.loads(content.strip())
                        c_raw, p_raw = parsed.get("clinician_notes"), parsed.get("patient_narrative")
                        if is_real:
                            ok_l, r_l = h.validate_raw_hybrid_lama(c_raw, p_raw, badge)
                            lolos_lama, alasan_lama = ok_l, ("" if ok_l else r_l)
                        ok_v3, r_v3 = h.validate_raw_hybrid_v3(c_raw, p_raw, badge)
                        lolos_v3, alasan_v3 = ok_v3, ("" if ok_v3 else r_v3)
                        if lolos_v3:
                            c_final = h.apply_facts(c_raw.strip(), facts)
                            p_final = h.apply_facts(p_raw.strip(), facts)
                            err_num = h.audit_rendered_narrative(c_final, p_final, a0, at, da, pac, badge)
                            nav_source = "llm_hybrid"
                        else:
                            kategori_gagal = "validator"
                    except Exception as exc:
                        kategori_gagal, alasan_v3 = "JSON rusak", str(exc)[:180]
                        if is_real:
                            alasan_lama = alasan_v3
            except (httpx.TimeoutException, TimeoutError):
                lat_ms = round((time.perf_counter() - t0) * 1000.0, 2)
                kategori_gagal, alasan_v3 = "timeout", "timeout_10s"
                if is_real:
                    alasan_lama = alasan_v3
            except httpx.RequestError as exc:
                lat_ms = round((time.perf_counter() - t0) * 1000.0, 2)
                kategori_gagal, alasan_v3 = "jaringan", f"request_error:{type(exc).__name__}"
                if is_real:
                    alasan_lama = alasan_v3

            if not lolos_v3:
                c_final, p_final, _ = generate_fallback_narrative(a0, at, da, pac, badge, unit="%")

            row = {
                "attempt": attempt, "timestamp_utc": ts_utc,
                "kondisi": "H2_t03", "temperature": 0.3, "provider": "gemini", "model": h.GEMINI_MODEL_ID,
                "prompt_sha256": h2_sha, "fewshot_sha256": ex_sha,
                "shuffle_seed": h.SHUFFLE_SEED, "urutan": case["urutan"],
                "patient": case["patient_id"], "pair": case["pair_id"], "status_tren": badge,
                "sintetis": case["sintetis"], "a0_pct": case["a0_pct"], "at_pct": case["at_pct"],
                "delta_a_pp": case["delta_a_pp"], "pac_pct": case["pac_pct"],
                "jawaban_mentah": jawaban_mentah, "clinician_notes_akhir": c_final,
                "patient_narrative_akhir": p_final, "lolos_lama": lolos_lama,
                "alasan_tolak_lama": alasan_lama, "lolos_v3": lolos_v3,
                "alasan_tolak_v3": alasan_v3, "narrative_source": nav_source,
                "kategori_gagal": kategori_gagal, "error_angka_tanda_satuan": err_num,
                "latensi_ms": f"{lat_ms:.2f}", "token_masuk": tok_in, "token_keluar": tok_out,
            }
            out_rows.append(row)
            out_jsonl.append({**row, "facts": facts, "user_payload": user_payload, "raw_response": raw_resp_obj})
            with OUT_CSV.open("w", newline="", encoding="utf-8") as f:
                w = csv.DictWriter(f, fieldnames=CSV_FIELDS)
                w.writeheader()
                w.writerows(out_rows)
            with OUT_JSONL.open("w", encoding="utf-8") as f:
                for item in out_jsonl:
                    f.write(json.dumps(item, ensure_ascii=False) + "\n")
            print(
                f"[{idx + 1}/15] a={attempt} {case['pair_id']:<14} ({badge:<9}, syn={case['sintetis']:<5}) -> lama={str(lolos_lama):<5} v3={lolos_v3} err={err_num} ({alasan_v3 or '-'}) {lat_ms:.0f}ms",
                flush=True,
            )
            if stop_now:
                print(f"[STOP] Dihentikan pada panggilan {idx + 1}/15 ({alasan_v3}, consec_503={consec_503})", flush=True)
                break

    # Generate additional manual review CSV for newly passed H2_t03 narratives
    rev_fields = [
        "id", "attempt", "kondisi", "pair", "status_tren", "sintetis", "jenis_narasi",
        "a0_pct", "at_pct", "delta_a_pp", "pac_pct", "teks_narasi",
        "fabrikasi_YN", "negasi_YN", "kausalitas_YN", "omisi_YN",
        "makna_angka_benar_YN", "nada_pasien", "keparahan", "catatan",
    ]
    rev_rows = []
    for r in out_rows:
        if r["lolos_v3"]:
            for jenis, col in (("klinisi", "clinician_notes_akhir"), ("pasien", "patient_narrative_akhir")):
                rev_rows.append({
                    "id": f"H2_t03|{r['pair']}|{jenis}", "attempt": r["attempt"], "kondisi": "H2_t03",
                    "pair": r["pair"], "status_tren": r["status_tren"], "sintetis": r["sintetis"],
                    "jenis_narasi": jenis, "a0_pct": r["a0_pct"], "at_pct": r["at_pct"],
                    "delta_a_pp": r["delta_a_pp"], "pac_pct": r["pac_pct"], "teks_narasi": r[col],
                    "fabrikasi_YN": "", "negasi_YN": "", "kausalitas_YN": "", "omisi_YN": "",
                    "makna_angka_benar_YN": "", "nada_pasien": "N/A" if jenis == "klinisi" else "",
                    "keparahan": "", "catatan": "",
                })
    with REVIEW_ADD_CSV.open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=rev_fields)
        w.writeheader()
        w.writerows(rev_rows)
    print(f"SAVED: {OUT_CSV} ({len(out_rows)} rows) & {REVIEW_ADD_CSV} ({len(rev_rows)} review rows)", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
