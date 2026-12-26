import argparse
from collections import Counter
import csv
from difflib import SequenceMatcher
import json
import os
from pathlib import Path
import re
import statistics
import sys
import time

import httpx

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "eval"))
sys.path.insert(0, str(REPO_ROOT / "backend"))

from app.services.narrative import generate_fallback_narrative  # noqa: E402
import sk4e_hybrid as h  # noqa: E402
import sk4f_diversity as f4  # noqa: E402

SK4G_CSV = h.SK4_DIR / "sk4g_results.csv"
SK4G_JSONL = h.SK4_DIR / "sk4g_raw.jsonl"

TYPED_TO_CANON = {
    "[[LUAS_AWAL]]": "[[A0]]",
    "[[LUAS_TERKINI]]": "[[AT]]",
    "[[SELISIH_POIN_PERSEN]]": "[[DA]]",
    "[[PAC_BERTANDA]]": "[[PAC]]",
    "[[PERSEN_PERUBAHAN]]": "[[PAC_ABS]]",
}
TYPED_PH_RE = re.compile(r"\[\[(?:LUAS_AWAL|LUAS_TERKINI|SELISIH_POIN_PERSEN|PAC_BERTANDA|PERSEN_PERUBAHAN)\]\]")
TEMPORAL_FORBIDDEN = ("durasi", "selisih waktu", "hari", "minggu", "bulan")
STATIC_BANNED_OPENERS = [
    "Evaluasi Longitudinal",
    "Pemantauan longitudinal",
    "Berdasarkan hasil pengukuran",
    "Berdasarkan hasil pemantauan",
    "Berdasarkan foto terbaru",
    "Dari foto pemeriksaan",
]

PROMPT_SK4G = """Anda adalah asisten dokumentasi klinis pemantauan ulkus kusta.
Gunakan metode Verbalized Sampling: hasilkan TEPAT 3 kandidat narasi yang benar-benar berbeda gaya dan susunan kalimatnya dalam format JSON:
{"candidates": [{"style": "...", "probability": 0.45, "clinician_notes": "...", "patient_narrative": "..."}, ...]}
Tiga kandidat harus mencakup variasi gaya (termasuk alternatif non-tipikal berprobabilitas lebih rendah, mis. 0.45, 0.35, 0.20) dengan struktur pembuka berbeda satu sama lain.

Aturan ketat untuk SETIAP kandidat:
1. TANPA ANGKA/DIGIT APA PUN (0-9, T1, T₁, A₀, jumlah hari, atau angka dalam kata) di kedua narasi. Gunakan HANYA penanda bermakna persis sesuai daftar pada masukan, masing-masing tepat satu kali:
   - "clinician_notes" (formal, ringkas): wajib memuat [[LUAS_AWAL]], [[LUAS_TERKINI]], [[SELISIH_POIN_PERSEN]], dan [[PAC_BERTANDA]]. Letakkan kata "awal" atau "sebelumnya" di dekat [[LUAS_AWAL]]; letakkan [[LUAS_TERKINI]] di klausa terpisah dengan satu label singkat ("terkini" atau "saat ini", jangan dobel "saat ini terkini" dan jangan dekat "awal"/"sebelumnya"); jangan menulis "selisih luas" sebelum [[PAC_BERTANDA]].
   - "patient_narrative" (hangat, sederhana, berempati):
     * Tren Menurun/Meningkat: wajib memuat [[LUAS_TERKINI]] dan [[PERSEN_PERUBAHAN]] saja (dilarang [[PAC_BERTANDA]], [[SELISIH_POIN_PERSEN]], [[LUAS_AWAL]]). Jangan tulis "selisih luas" sebelum [[PERSEN_PERUBAHAN]] dan jangan dekatkan [[LUAS_TERKINI]] ke kata "awal"/"sebelumnya".
     * Tren Stabil: wajib memuat [[LUAS_TERKINI]] saja (dilarang [[PERSEN_PERUBAHAN]], [[PAC_BERTANDA]], [[SELISIH_POIN_PERSEN]], [[LUAS_AWAL]]).
2. JANGAN tambah simbol %, +, -, "poin persentase", cm, mm, atau satuan lain di sekitar penanda (sudah terisi otomatis di dalam penanda).
3. Dilarang menulis kata morfologi/jaringan ("tepi", "batas jaringan", "morfologi", "jaringan", "granulasi", "nekrotik", "slough", "eksudat", "infeksi", "warna", "kedalaman", "bengkak", "kemerahan", "nanah", "bau", "perdarahan"), kata temporal/waktu ("durasi", "selisih waktu", "hari", "minggu", "bulan"), maupun kata terlarang ("membaik", "memburuk", "sembuh", "diagnosis" di luar "bukan diagnosis medis", "resep", "tenang", "jangan khawatir", "tidak perlu cemas", "baik-baik saja").
4. WAJIB sebut minimal satu kata kunci eksak sesuai status tren dan dilarang kata berlawanan:
   - Tren Menurun: wajib salah satu dari ("menurun", "mengecil", "penurunan", "lebih kecil", "berkurang"); dilarang ("meningkat", "membesar", "perluasan", "lebih besar", "bertambah").
   - Tren Meningkat: wajib salah satu dari ("meningkat", "membesar", "perluasan", "lebih besar", "bertambah"); dilarang ("menurun", "mengecil", "penurunan", "lebih kecil", "berkurang"); dan "patient_narrative" wajib mengajak konsultasi/periksakan/hubungi perawat, dokter, atau tenaga medis.
   - Tren Stabil: wajib salah satu dari ("stabil", "tidak berubah", "tidak terdeteksi perubahan") dan dilarang kata penurunan atau pembesaran ukuran.
5. Disclaimer WAJIB di KEDUA narasi: sebutkan kata "estimasi", "foto", "bukan diagnosis medis", serta pemeriksaan oleh perawat, dokter, atau tenaga medis.
6. DILARANG memulai kalimat dengan frasa mana pun dalam daftar "avoid_openers" pada masukan."""

CSV_FIELDS = [
    "urutan", "patient", "pair", "status_tren", "sintetis",
    "a0_pct", "at_pct", "delta_a_pp", "pac_pct",
    "candidates_total", "candidates_valid", "selected_idx", "selected_style", "selected_prob",
    "rejected_reasons_all", "jawaban_mentah", "clinician_notes_akhir", "patient_narrative_akhir",
    "lolos_v3", "alasan_tolak_v3", "narrative_source", "kategori_gagal",
    "error_angka_tanda_satuan", "latensi_ms", "token_masuk", "token_keluar",
]


def validate_typed_v3(c_raw: str, p_raw: str, badge: str) -> tuple[bool, str, str, str]:
    if not isinstance(c_raw, str) or not isinstance(p_raw, str):
        return False, "tipe_bukan_string", "", ""
    for label, txt in (("clinician_notes", c_raw), ("patient_narrative", p_raw)):
        found = h.PLACEHOLDER_RE.findall(txt)
        unknown = [tok for tok in found if tok not in TYPED_TO_CANON]
        if unknown:
            return False, f"penanda_tak_dikenal:{label}:{unknown[0]}", "", ""
        low = txt.lower()
        for w in TEMPORAL_FORBIDDEN:
            if re.search(rf"\b{re.escape(w)}\b", low):
                return False, f"kata_temporal:{label}:{w}", "", ""
    c_canon = TYPED_PH_RE.sub(lambda m: TYPED_TO_CANON[m.group(0)], c_raw.strip())
    p_canon = TYPED_PH_RE.sub(lambda m: TYPED_TO_CANON[m.group(0)], p_raw.strip())
    ok, reason = h.validate_raw_hybrid_v3(c_canon, p_canon, badge)
    return ok, reason, c_canon, p_canon


def build_vs_gemini_body(user_payload: dict) -> dict:
    return {
        "systemInstruction": {"parts": [{"text": PROMPT_SK4G}]},
        "contents": [{"role": "user", "parts": [{"text": json.dumps(user_payload, ensure_ascii=False)}]}],
        "generationConfig": {
            "temperature": 0.5,
            "maxOutputTokens": 1200,
            "responseMimeType": "application/json",
            "responseSchema": {
                "type": "OBJECT",
                "properties": {
                    "candidates": {
                        "type": "ARRAY",
                        "items": {
                            "type": "OBJECT",
                            "properties": {
                                "style": {"type": "STRING"},
                                "probability": {"type": "NUMBER"},
                                "clinician_notes": {"type": "STRING"},
                                "patient_narrative": {"type": "STRING"},
                            },
                            "required": ["style", "probability", "clinician_notes", "patient_narrative"],
                        },
                    }
                },
                "required": ["candidates"],
            },
        },
    }


def _distinct_n(texts: list[str], n: int) -> float:
    grams: list[tuple[str, ...]] = []
    for txt in texts:
        words = re.findall(r"[a-zA-Z0-9\u00c0-\u024f]+", h._norm_for_sim(txt).lower())
        grams.extend(tuple(words[i : i + n]) for i in range(max(0, len(words) - n + 1)))
    return round(len(set(grams)) / len(grams) * 100.0, 2) if grams else 0.0


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--provider", choices=("gemini", "gateway"), default="gemini")
    args = parser.parse_args()

    if args.provider == "gemini":
        api_key = h._read_gemini_key()
        if not api_key:
            print("ERROR: GEMINI_API_KEY kosong.", file=sys.stderr)
            return 1
        url = h.GEMINI_URL
        headers = {"Content-Type": "application/json", "x-goog-api-key": api_key}
        out_csv, out_jsonl = SK4G_CSV, SK4G_JSONL
    else:
        api_key = os.environ.get("WEIZE_API_KEY", "").strip()
        if not api_key:
            print("ERROR: WEIZE_API_KEY kosong.", file=sys.stderr)
            return 1
        url = h.GATEWAY_URL
        headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
        out_csv = h.SK4_DIR / "sk4g_weize_results.csv"
        out_jsonl = h.SK4_DIR / "sk4g_weize_raw.jsonl"

    by_id = {c["pair_id"]: c for c in h.build_dataset()}
    cases = [by_id[pid] for pid in f4.PILOT_ORDER_IDS]

    csv_rows, jsonl_rows = [], []
    recent_openers: list[str] = []
    accepted_norms_by_status: dict[str, list[tuple[str, str]]] = {"menurun": [], "meningkat": [], "stabil": []}

    with httpx.Client(timeout=10.0) as client:
        for idx, case in enumerate(cases):
            if idx > 0:
                time.sleep(1.0)
            a0, at = float(case["a0_pct"]), float(case["at_pct"])
            da, pac = float(case["delta_a_pp"]), float(case["pac_pct"])
            badge, trend_status = case["badge"], case["trend_status"]
            facts = h.render_facts(a0, at, da, pac, trend_status)

            p_holders = ["[[LUAS_TERKINI]]"] if badge == "stabil" else ["[[LUAS_TERKINI]]", "[[PERSEN_PERUBAHAN]]"]
            user_payload = {
                "trend_status": trend_status,
                "placeholders_clinician": ["[[LUAS_AWAL]]", "[[LUAS_TERKINI]]", "[[SELISIH_POIN_PERSEN]]", "[[PAC_BERTANDA]]"],
                "placeholders_patient": p_holders,
                "avoid_openers": STATIC_BANNED_OPENERS + recent_openers[-4:],
            }
            body = (
                build_vs_gemini_body(user_payload)
                if args.provider == "gemini"
                else {
                    "model": h.GATEWAY_MODEL_ID,
                    "messages": [
                        {"role": "system", "content": PROMPT_SK4G},
                        {"role": "user", "content": json.dumps(user_payload, ensure_ascii=False)},
                    ],
                    "temperature": 0.5,
                    "max_tokens": 1200,
                    "reasoning_effort": "none",
                }
            )

            jawaban_mentah, c_final, p_final = "", "", ""
            lolos_v3, alasan_v3, kategori_gagal = False, "", ""
            nav_source, err_num = "template_fallback", "-"
            cand_total, cand_valid = 0, 0
            sel_idx: int | str = ""
            sel_style, sel_prob = "", ""
            rej_all: list[str] = []
            tok_in: int | str = ""
            tok_out: int | str = ""
            raw_resp_obj: object = None
            hit_429 = False

            t0 = time.perf_counter()
            try:
                resp = client.post(url, json=body, headers=headers)
                lat_ms = round((time.perf_counter() - t0) * 1000.0, 2)
                if resp.status_code == 429 or resp.status_code == 402 or "quota" in resp.text.lower() or "insufficient" in resp.text.lower():
                    kategori_gagal, alasan_v3 = "429", f"http_{resp.status_code}"
                    raw_resp_obj = resp.text[:500]
                    hit_429 = True
                elif resp.status_code != 200:
                    kategori_gagal, alasan_v3 = "jaringan", f"http_{resp.status_code}"
                    raw_resp_obj = resp.text[:500]
                else:
                    raw_resp_obj = resp.json()
                    if args.provider == "gemini":
                        um = raw_resp_obj.get("usageMetadata") if isinstance(raw_resp_obj, dict) else None
                        if isinstance(um, dict):
                            tok_in, tok_out = um.get("promptTokenCount", ""), um.get("candidatesTokenCount", "")
                        try:
                            cands_raw = raw_resp_obj.get("candidates") or []
                            content = ((cands_raw[0].get("content") or {}).get("parts") or [])[0].get("text", "")
                        except (IndexError, KeyError, TypeError, AttributeError):
                            content = ""
                    else:
                        usage = raw_resp_obj.get("usage") if isinstance(raw_resp_obj, dict) else None
                        if isinstance(usage, dict):
                            tok_in, tok_out = usage.get("prompt_tokens", ""), usage.get("completion_tokens", "")
                        try:
                            choices = raw_resp_obj.get("choices") or []
                            content = (choices[0].get("message") or {}).get("content", "")
                        except (IndexError, KeyError, TypeError, AttributeError):
                            content = ""
                    try:
                        if not isinstance(content, str) or not content.strip():
                            raise ValueError("empty content")
                        jawaban_mentah = content
                        parsed = json.loads(content.strip())
                        cand_list = parsed.get("candidates") if isinstance(parsed, dict) else None
                        if not isinstance(cand_list, list) or not cand_list:
                            raise ValueError("candidates kosong")
                        cand_total = len(cand_list)

                        valid_pool = []
                        for ci, cand in enumerate(cand_list):
                            if not isinstance(cand, dict):
                                rej_all.append(f"c{ci}:not_dict")
                                continue
                            ok, reason, c_canon, p_canon = validate_typed_v3(
                                cand.get("clinician_notes"), cand.get("patient_narrative"), badge  # type: ignore[arg-type]
                            )
                            if ok:
                                c_ren = h.apply_facts(c_canon, facts)
                                p_ren = h.apply_facts(p_canon, facts)
                                c_norm, p_norm = h._norm_for_sim(c_ren), h._norm_for_sim(p_ren)
                                prev_list = accepted_norms_by_status[badge]
                                if prev_list:
                                    sim_score = max(
                                        0.5 * SequenceMatcher(None, c_norm, pc).ratio() + 0.5 * SequenceMatcher(None, p_norm, pp).ratio()
                                        for pc, pp in prev_list
                                    )
                                elif badge in h.PROMPT_V2_REF_EXAMPLES:
                                    ref = h.PROMPT_V2_REF_EXAMPLES[badge]
                                    sim_score = 0.5 * SequenceMatcher(None, c_norm, h._norm_for_sim(ref["clinician_notes"])).ratio() + 0.5 * SequenceMatcher(None, p_norm, h._norm_for_sim(ref["patient_narrative"])).ratio()
                                else:
                                    sim_score = 0.0
                                prob = float(cand.get("probability", 1.0)) if isinstance(cand.get("probability"), (int, float)) else 1.0
                                valid_pool.append((sim_score, prob, ci, str(cand.get("style", "")), c_ren, p_ren, c_norm, p_norm))
                            else:
                                rej_all.append(f"c{ci}:{reason}")

                        cand_valid = len(valid_pool)
                        if valid_pool:
                            valid_pool.sort(key=lambda x: (round(x[0], 4), x[1]))
                            _, prob, ci, st_lbl, c_final, p_final, c_norm, p_norm = valid_pool[0]
                            sel_idx, sel_style, sel_prob = ci, st_lbl, f"{prob:.2f}"
                            lolos_v3 = True
                            nav_source = "llm_vs_critic"
                            err_num = h.audit_rendered_narrative(c_final, p_final, a0, at, da, pac, badge)
                            accepted_norms_by_status[badge].append((c_norm, p_norm))
                            recent_openers.append(h._opening_5w(p_final))
                        else:
                            kategori_gagal = "validator"
                            alasan_v3 = "; ".join(rej_all)[:220]
                    except (ValueError, json.JSONDecodeError, KeyError, TypeError, IndexError) as exc:
                        kategori_gagal, alasan_v3 = "JSON rusak", str(exc)[:180]
            except (httpx.TimeoutException, TimeoutError):
                lat_ms = round((time.perf_counter() - t0) * 1000.0, 2)
                kategori_gagal, alasan_v3 = "timeout", "timeout_10s"
            except httpx.RequestError as exc:
                lat_ms = round((time.perf_counter() - t0) * 1000.0, 2)
                kategori_gagal, alasan_v3 = "jaringan", f"request_error:{type(exc).__name__}"

            if not lolos_v3:
                c_final, p_final, _ = generate_fallback_narrative(a0, at, da, pac, badge, unit="%")  # type: ignore[arg-type]

            row = {
                "urutan": idx + 1, "patient": case["patient_id"], "pair": case["pair_id"],
                "status_tren": badge, "sintetis": case["sintetis"], "a0_pct": case["a0_pct"],
                "at_pct": case["at_pct"], "delta_a_pp": case["delta_a_pp"], "pac_pct": case["pac_pct"],
                "candidates_total": cand_total, "candidates_valid": cand_valid, "selected_idx": sel_idx,
                "selected_style": sel_style, "selected_prob": sel_prob, "rejected_reasons_all": "; ".join(rej_all),
                "jawaban_mentah": jawaban_mentah, "clinician_notes_akhir": c_final, "patient_narrative_akhir": p_final,
                "lolos_v3": lolos_v3, "alasan_tolak_v3": alasan_v3, "narrative_source": nav_source,
                "kategori_gagal": kategori_gagal, "error_angka_tanda_satuan": err_num,
                "latensi_ms": f"{lat_ms:.2f}", "token_masuk": tok_in, "token_keluar": tok_out,
            }
            csv_rows.append(row)
            jsonl_rows.append({**row, "user_payload": user_payload, "raw_response": raw_resp_obj})
            with out_csv.open("w", newline="", encoding="utf-8") as f:
                w = csv.DictWriter(f, fieldnames=CSV_FIELDS)
                w.writeheader()
                w.writerows(csv_rows)
            with out_jsonl.open("w", encoding="utf-8") as f:
                for item in jsonl_rows:
                    f.write(json.dumps(item, ensure_ascii=False) + "\n")
            print(
                f"[{idx + 1}/12] {case['pair_id']} ({badge}) -> valid={cand_valid}/{cand_total} sel={sel_idx}({sel_style}) v3={lolos_v3} err={err_num} ({alasan_v3 or '-'}) {lat_ms:.0f}ms",
                flush=True,
            )
            if hit_429:
                print(f"[STOP_429] Berhenti di panggilan {idx + 1}/12", flush=True)
                break

    summary = f4.analyze_sk4f(csv_rows)
    passed = [r for r in csv_rows if r["lolos_v3"] in (True, "True")]
    summary["distinct_n"] = {
        "clinician_d1": _distinct_n([r["clinician_notes_akhir"] for r in passed], 1),
        "clinician_d2": _distinct_n([r["clinician_notes_akhir"] for r in passed], 2),
        "patient_d1": _distinct_n([r["patient_narrative_akhir"] for r in passed], 1),
        "patient_d2": _distinct_n([r["patient_narrative_akhir"] for r in passed], 2),
    }
    print("\n=== SK4G_SUMMARY ===")
    print(json.dumps(summary, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
