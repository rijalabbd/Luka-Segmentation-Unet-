import csv
from difflib import SequenceMatcher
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
OUT_CSV = h.SK4_DIR / "sk4e_provider_compare.csv"
OUT_JSONL = h.SK4_DIR / "sk4e_provider_compare_raw.jsonl"
CASES_6 = (
    "P10T_1->P10T_6",
    "P18T_1->P18T_2",
    "P10T_1->P10T_2",
    "P22T_1->P22T_2",
    "SYN_STAB_1",
    "SYN_STAB_4",
)
CSV_FIELDS = [
    "kasus", "status_tren", "sintetis", "provider", "model_requested", "model_reported",
    "prompt_sha256", "fewshot_sha256", "status", "latensi_ms", "token_keluar",
    "lolos_v3", "alasan_tolak_v3", "error_angka_tanda_satuan",
    "clinician_notes", "patient_narrative",
    "kemiripan_A_vs_B_klinisi_pct", "kemiripan_A_vs_B_pasien_pct", "pembuka_pasien_sama",
]


def _pick_wize_model(client: httpx.Client, api_key: str) -> tuple[str, bool]:
    r = client.get(
        "https://weizerouter.web.id/v1/models",
        headers={"Authorization": f"Bearer {api_key}"},
        timeout=10.0,
    )
    r.raise_for_status()
    ids = {m.get("id") for m in r.json().get("data", []) if isinstance(m, dict)}
    for cand in (h.GEMINI_MODEL_ID, f"wz/{h.GEMINI_MODEL_ID}"):
        if cand in ids:
            return cand, True
    return h.GATEWAY_MODEL_ID, False


def _call_one(client: httpx.Client, provider: str, model_req: str, user_payload: dict, api_key: str) -> dict:
    if provider == "A_google":
        url = h.GEMINI_URL
        headers = {"Content-Type": "application/json", "x-goog-api-key": api_key}
        body = h.build_gemini_request_body(h.PROMPT_H2, user_payload, 0.3)
    else:
        url = h.GATEWAY_URL
        headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
        body = {
            "model": model_req,
            "messages": [
                {"role": "system", "content": h.PROMPT_H2},
                {"role": "user", "content": json.dumps(user_payload, ensure_ascii=False)},
            ],
            "temperature": 0.3,
            "max_tokens": 800,
            "reasoning_effort": "none",
        }

    t0 = time.perf_counter()
    try:
        resp = client.post(url, json=body, headers=headers)
        lat_ms = round((time.perf_counter() - t0) * 1000.0, 2)
        if resp.status_code == 200:
            data = resp.json()
            if provider == "A_google":
                reported = str(data.get("modelVersion", ""))
                tok_out = (data.get("usageMetadata") or {}).get("candidatesTokenCount", "")
                cands = data.get("candidates") or []
                content = (((cands[0].get("content") or {}).get("parts") or [{}])[0].get("text", "")) if cands else ""
            else:
                reported = str(data.get("model", ""))
                tok_out = (data.get("usage") or {}).get("completion_tokens", "")
                choices = data.get("choices") or []
                content = ((choices[0].get("message") or {}).get("content", "")) if choices else ""
            return {"status": "ok", "lat_ms": lat_ms, "tok_out": tok_out, "reported": reported, "content": content, "raw": data}
        code = str(resp.status_code)
        st = code if code in ("503", "429") else f"lain:http_{code}"
        return {"status": st, "lat_ms": lat_ms, "tok_out": "", "reported": "", "content": "", "raw": resp.text[:400]}
    except (httpx.TimeoutException, TimeoutError):
        return {"status": "timeout", "lat_ms": round((time.perf_counter() - t0) * 1000.0, 2), "tok_out": "", "reported": "", "content": "", "raw": "timeout_10s"}
    except httpx.RequestError as exc:
        return {"status": f"lain:{type(exc).__name__}", "lat_ms": round((time.perf_counter() - t0) * 1000.0, 2), "tok_out": "", "reported": "", "content": "", "raw": str(exc)[:300]}


def main() -> int:
    # 1. Verify exact frozen hashes before any API call
    h2_sha, ex_sha = h._prompt_hashes()["H2_t03"]
    if not h2_sha.startswith(EXPECTED_PROMPT_PREFIX) or not ex_sha.startswith(EXPECTED_FEWSHOT_PREFIX):
        print(f"ERROR: Hash mismatch! prompt={h2_sha}, fewshot={ex_sha}", file=sys.stderr)
        return 2
    print(f"HASH_OK: prompt={h2_sha[:12]}... fewshot={ex_sha[:12]}...", flush=True)

    g_key = os.environ.get("GEMINI_API_KEY", "").strip()
    w_key = os.environ.get("WEIZE_API_KEY", "").strip()
    if not g_key or not w_key:
        print("ERROR: GEMINI_API_KEY dan WEIZE_API_KEY harus diset di env.", file=sys.stderr)
        return 1

    by_id = {c["pair_id"]: c for c in h.build_dataset()}
    cases = [by_id[pid] for pid in CASES_6]

    rows: list[dict] = []
    raw_log: list[dict] = []
    first_call = True

    with httpx.Client(timeout=10.0) as client:
        wize_model, same_avail = _pick_wize_model(client, w_key)
        print(f"WIZE_MODEL: requested={wize_model} (same_gemini_available={same_avail})", flush=True)

        for case in cases:
            a0, at = float(case["a0_pct"]), float(case["at_pct"])
            da, pac = float(case["delta_a_pp"]), float(case["pac_pct"])
            badge, trend_status = case["badge"], case["trend_status"]
            facts = h.render_facts(a0, at, da, pac, trend_status)
            user_payload = h._user_payload_for(trend_status, badge)

            pair_results: dict[str, dict] = {}
            for prov, m_req, key in (("A_google", h.GEMINI_MODEL_ID, g_key), ("B_wize", wize_model, w_key)):
                if not first_call:
                    time.sleep(1.0)
                first_call = False
                res = _call_one(client, prov, m_req, user_payload, key)

                lolos_v3, alasan_v3, err_num = False, "", "-"
                c_fin, p_fin = "", ""
                if res["status"] == "ok":
                    try:
                        parsed = json.loads(res["content"].strip())
                        c_raw, p_raw = parsed.get("clinician_notes"), parsed.get("patient_narrative")
                        ok_v3, r_v3 = h.validate_raw_hybrid_v3(c_raw, p_raw, badge)
                        if ok_v3:
                            lolos_v3 = True
                            c_fin = h.apply_facts(c_raw.strip(), facts)
                            p_fin = h.apply_facts(p_raw.strip(), facts)
                            err_num = h.audit_rendered_narrative(c_fin, p_fin, a0, at, da, pac, badge)
                        else:
                            alasan_v3 = r_v3
                    except Exception as exc:
                        alasan_v3 = f"json_rusak:{str(exc)[:120]}"
                if not lolos_v3 and res["status"] == "ok":
                    c_fb, p_fb, _ = generate_fallback_narrative(a0, at, da, pac, badge, unit="%")
                    c_fin, p_fin = c_fb, p_fb

                row = {
                    "kasus": case["pair_id"], "status_tren": badge, "sintetis": case["sintetis"],
                    "provider": prov, "model_requested": m_req, "model_reported": res["reported"],
                    "prompt_sha256": h2_sha, "fewshot_sha256": ex_sha,
                    "status": res["status"], "latensi_ms": f"{res['lat_ms']:.2f}", "token_keluar": res["tok_out"],
                    "lolos_v3": lolos_v3, "alasan_tolak_v3": alasan_v3, "error_angka_tanda_satuan": err_num,
                    "clinician_notes": c_fin, "patient_narrative": p_fin,
                    "kemiripan_A_vs_B_klinisi_pct": "", "kemiripan_A_vs_B_pasien_pct": "", "pembuka_pasien_sama": "",
                }
                pair_results[prov] = row
                rows.append(row)
                raw_log.append({**row, "raw_content": res["content"], "raw_response": res["raw"]})
                print(
                    f"  {case['pair_id']:<14} | {prov:<8} | req={m_req} rep={res['reported'] or '-'} | st={res['status']:<7} | v3={lolos_v3} ({alasan_v3 or '-'}) | {res['lat_ms']:.0f}ms | tok_out={res['tok_out']}",
                    flush=True,
                )

            ra, rb = pair_results["A_google"], pair_results["B_wize"]
            if ra["status"] == "ok" and rb["status"] == "ok" and ra["clinician_notes"] and rb["clinician_notes"]:
                sim_c = round(SequenceMatcher(None, h._norm_for_sim(ra["clinician_notes"]), h._norm_for_sim(rb["clinician_notes"])).ratio() * 100.0, 2)
                sim_p = round(SequenceMatcher(None, h._norm_for_sim(ra["patient_narrative"]), h._norm_for_sim(rb["patient_narrative"])).ratio() * 100.0, 2)
                same_open = h._opening_5w(ra["patient_narrative"]) == h._opening_5w(rb["patient_narrative"])
                for r in (ra, rb):
                    r["kemiripan_A_vs_B_klinisi_pct"] = f"{sim_c:.2f}"
                    r["kemiripan_A_vs_B_pasien_pct"] = f"{sim_p:.2f}"
                    r["pembuka_pasien_sama"] = str(same_open)

    with OUT_CSV.open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=CSV_FIELDS)
        w.writeheader()
        w.writerows(rows)
    with OUT_JSONL.open("w", encoding="utf-8") as f:
        for item in raw_log:
            f.write(json.dumps(item, ensure_ascii=False) + "\n")
    print(f"SAVED: {OUT_CSV} ({len(rows)} rows)", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
