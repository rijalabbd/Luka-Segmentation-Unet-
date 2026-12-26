from collections import Counter
import csv
from difflib import SequenceMatcher
import json
from pathlib import Path
import statistics
import sys
import time

import httpx

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "eval"))
sys.path.insert(0, str(REPO_ROOT / "backend"))

from app.services.narrative import generate_fallback_narrative  # noqa: E402
import sk4e_hybrid as h  # noqa: E402

SK4F_CSV = h.SK4_DIR / "sk4f_results.csv"
SK4F_JSONL = h.SK4_DIR / "sk4f_raw.jsonl"

# Urutan interleaved: [menurun, meningkat, stabil, menurun, meningkat, menurun, meningkat, stabil, menurun, meningkat, menurun, meningkat]
PILOT_ORDER_IDS = (
    "P10T_1->P10T_5",
    "P10T_1->P10T_2",
    "SYN_STAB_1",
    "P15T_1->P15T_2",
    "P10T_1->P10T_3",
    "P16T_1->P16T_2",
    "P16T_1->P16T_4",
    "SYN_STAB_4",
    "P17T_1->P17T_2",
    "P22T_1->P22T_2",
    "P23T_1->P23T_4",
    "P25T_1->P25T_2",
)

DISCOURSE_PLANS = (
    {
        "plan_id": "P1_current_first",
        "clinician_angle": "Mulai dari luas terkini [[AT]], bandingkan ke luas awal [[A0]] serta [[DA]] dan [[PAC]], akhiri dengan estimasi foto & bukan diagnosis medis.",
        "patient_angle": "Sampaikan langsung angka luas saat ini [[AT]] lebih dulu, jelaskan arah perubahannya (+ [[PAC_ABS]] jika bukan stabil), baru tutup dengan imbauan periksa dan estimasi foto.",
    },
    {
        "plan_id": "P2_change_lead",
        "clinician_angle": "Awali dengan ringkasan arah tren plus nilai [[PAC]] dan [[DA]], lanjutkan perbandingan awal [[A0]] terhadap kondisi kini [[AT]], tutup dengan disclaimer.",
        "patient_angle": "Buka dengan kabar arah perubahan ukuran luka (dengan [[PAC_ABS]] untuk naik/turun), lalu sebut luas sekarang [[AT]], akhiri ajakan konsultasi & disclaimer foto.",
    },
    {
        "plan_id": "P3_concise_2sent",
        "clinician_angle": "Tulis tepat dua kalimat padat: kalimat pertama seluruh data ukur (awal [[A0]], kini [[AT]], [[DA]], [[PAC]]), kalimat kedua estimasi foto bukan diagnosis medis dan saran periksa.",
        "patient_angle": "Tulis tepat dua kalimat hangat sederhana: kalimat pertama kondisi saat ini [[AT]] (plus [[PAC_ABS]] jika naik/turun), kalimat kedua pesan periksa tenaga medis dan estimasi foto.",
    },
    {
        "plan_id": "P4_followup_framing",
        "clinician_angle": "Buka dengan konteks catatan tindak lanjut klinis (mis. 'Pada kunjungan pantauan kali ini...'), cantumkan awal [[A0]] ke terkini [[AT]] ([[DA]], [[PAC]]), lalu disclaimer.",
        "patient_angle": "Awali dengan konteks kunjungan kontrol (mis. 'Pada pemeriksaan foto kali ini...'), jelaskan luas saat ini [[AT]] (dan [[PAC_ABS]] bila bukan stabil), tutup disclaimer & periksa dokter/perawat.",
    },
    {
        "plan_id": "P5_empathetic_direct",
        "clinician_angle": "Gaya laporan medis objektif singkat tanpa frasa klise, uraikan perbandingan pengukuran awal [[A0]] terhadap [[AT]] ([[DA]], [[PAC]]), tutup estimasi visual foto.",
        "patient_angle": "Awali dengan sapaan langsung yang hangat dan membumi (mis. 'Kabar dari pengukuran luka Anda...' atau 'Untuk kondisi luka Anda saat ini...'), hindari kalimat pembuka kaku, cantumkan [[AT]] dan ajakan periksa.",
    },
    {
        "plan_id": "P6_contrast_structure",
        "clinician_angle": "Gunakan struktur kontras ('Dibandingkan pengukuran awal [[A0]], luas terkini [[AT]]...'), sertakan [[DA]] serta [[PAC]], akhiri dengan estimasi visual foto & tindak lanjut.",
        "patient_angle": "Gunakan sudut pandang kondisi sekarang ('Jika dilihat pada foto terbaru, ukuran luka kini [[AT]]...'), hubungkan dengan arah tren (serta [[PAC_ABS]] bila ada), akhiri estimasi foto & anjuran medis.",
    },
)

PROMPT_SK4F = """Anda adalah asisten dokumentasi klinis pemantauan ulkus kusta.
Hasilkan HANYA objek JSON valid (tanpa markdown) dengan tepat dua kunci: "clinician_notes" dan "patient_narrative".

Wajib ikuti "discourse_plan" pada masukan agar gaya, sudut pandang, dan susunan kalimat setiap panggilan berbeda-beda:
1. TANPA ANGKA/DIGIT APA PUN (0-9, T1, T₁, A₀, hari, atau angka dalam kata) di kedua narasi. Pakai HANYA penanda persis: [[A0]], [[AT]], [[DA]], [[PAC]], [[PAC_ABS]] sesuai daftar penanda masukan, masing-masing tepat satu kali per peran.
2. JANGAN tambah simbol %, +, -, "poin persentase", cm, mm, atau satuan lain di dekat penanda.
3. Aturan penempatan penanda (patuhi ketat):
   - Di "clinician_notes" (formal, ringkas): pakai [[A0]], [[AT]], [[DA]], [[PAC]]. Letakkan kata "awal" atau "sebelumnya" di dekat [[A0]]; pisahkan konteks [[AT]] di frasa/klausa sendiri dengan label "terkini"/"saat ini"/"sekarang" (jangan dekat "awal"/"sebelumnya"); jangan menulis "selisih luas" sebelum [[PAC]].
   - Di "patient_narrative" (hangat, sederhana, berempati):
     * Tren Menurun/Meningkat: wajib [[AT]] dan [[PAC_ABS]]. Dilarang [[PAC]], [[DA]], [[A0]]. Jangan tulis "selisih luas" sebelum [[PAC_ABS]] dan jangan dekatkan [[AT]] ke kata "awal"/"sebelumnya".
     * Tren Stabil: wajib [[AT]] saja. Dilarang [[PAC_ABS]], [[PAC]], [[DA]], [[A0]].
4. Bahasa observasional murni tentang luas area: dilarang menulis kata morfologi/kondisi jaringan ("tepi", "batas jaringan", "morfologi", "jaringan", "granulasi", "nekrotik", "slough", "eksudat", "infeksi", "warna", "kedalaman", "bengkak", "kemerahan", "nanah", "bau", "perdarahan") maupun kata terlarang ("membaik", "memburuk", "sembuh", "diagnosis" di luar "bukan diagnosis medis", "resep", "tenang", "jangan khawatir", "tidak perlu cemas", "baik-baik saja").
5. WAJIB sebut minimal satu kata kunci eksak sesuai status tren dan dilarang memakai kata berlawanan (JANGAN hanya memakai kata turunan seperti "peningkatan" atau "pembesaran" tanpa kata eksak berikut):
   - Jika Tren Menurun: wajib memuat minimal satu kata eksak ("menurun", "mengecil", "penurunan", "lebih kecil", "berkurang"); dilarang ("meningkat", "membesar", "perluasan", "lebih besar", "bertambah").
   - Jika Tren Meningkat: wajib memuat minimal satu kata eksak ("meningkat", "membesar", "perluasan", "lebih besar", "bertambah"); dilarang ("menurun", "mengecil", "penurunan", "lebih kecil", "berkurang"); dan "patient_narrative" wajib mengajak konsultasi/periksakan/hubungi perawat, dokter, atau tenaga medis.
   - Jika Tren Stabil: wajib memuat minimal satu frasa eksak ("stabil", "tidak berubah", "tidak terdeteksi perubahan") dan dilarang kata penurunan atau pembesaran ukuran.
6. Disclaimer WAJIB di KEDUA narasi: setiap narasi harus menyebut kata "estimasi", "foto", "bukan diagnosis medis", dan pemeriksaan oleh perawat, dokter, atau tenaga medis.
7. LARANGAN PEMBUKA KLISE v1/v2: DILARANG memulai "clinician_notes" atau "patient_narrative" dengan frasa: "Evaluasi Longitudinal", "Pemantauan longitudinal", "Berdasarkan hasil pengukuran", "Berdasarkan hasil pemantauan", "Berdasarkan foto terbaru", atau "Dari foto pemeriksaan"."""

CSV_FIELDS = [
    "plan_id", "urutan", "patient", "pair", "status_tren", "sintetis",
    "a0_pct", "at_pct", "delta_a_pp", "pac_pct",
    "jawaban_mentah", "clinician_notes_akhir", "patient_narrative_akhir",
    "lolos_v3", "alasan_tolak_v3", "narrative_source", "kategori_gagal",
    "error_angka_tanda_satuan", "latensi_ms", "token_masuk", "token_keluar",
]


def _sim_pair_list(norms: list[str]) -> dict:
    seqs, jacs = [], []
    for i in range(len(norms)):
        for j in range(i + 1, len(norms)):
            seqs.append(SequenceMatcher(None, norms[i], norms[j]).ratio() * 100.0)
            jacs.append(h._jaccard3(norms[i], norms[j]))
    return {
        "pairs": len(seqs),
        "seq_mean": round(statistics.mean(seqs), 2),
        "seq_min": round(min(seqs), 2),
        "seq_max": round(max(seqs), 2),
        "jac3_mean": round(statistics.mean(jacs), 2),
    }


def _sim_vs_ref(items: list[dict], ref_fn, c_col: str, p_col: str) -> dict:
    out = {}
    for field, col in (("clinician_notes", c_col), ("patient_narrative", p_col)):
        seqs, jacs = [], []
        for r in items:
            a = h._norm_for_sim(r[col])
            ref_txt = ref_fn(r, field)
            if not ref_txt:
                continue
            b = h._norm_for_sim(ref_txt)
            seqs.append(SequenceMatcher(None, a, b).ratio() * 100.0)
            jacs.append(h._jaccard3(a, b))
        if seqs:
            out[field] = {
                "n": len(seqs),
                "seq_mean": round(statistics.mean(seqs), 2),
                "seq_min": round(min(seqs), 2),
                "seq_max": round(max(seqs), 2),
                "jac3_mean": round(statistics.mean(jacs), 2),
            }
    return out


def analyze_sk4f(rows: list[dict]) -> dict:
    real = [r for r in rows if r["sintetis"] == "False"]
    syn = [r for r in rows if r["sintetis"] == "True"]
    passed = [r for r in rows if r["lolos_v3"] in (True, "True")]

    def _ref_v1(r: dict, field: str) -> str:
        c_fb, p_fb, _ = generate_fallback_narrative(
            float(r["a0_pct"]), float(r["at_pct"]), float(r["delta_a_pp"]), float(r["pac_pct"]), r["status_tren"], unit="%"
        )
        return c_fb if field == "clinician_notes" else p_fb

    def _ref_v2(r: dict, field: str) -> str:
        if r["status_tren"] in h.PROMPT_V2_REF_EXAMPLES:
            return h.PROMPT_V2_REF_EXAMPLES[r["status_tren"]][field]
        return ""

    within = {}
    for st in ("menurun", "meningkat", "stabil"):
        sub = [r for r in passed if r["status_tren"] == st]
        if len(sub) >= 2:
            within[f"{st}|clinician_notes"] = _sim_pair_list([h._norm_for_sim(x["clinician_notes_akhir"]) for x in sub])
            within[f"{st}|patient_narrative"] = _sim_pair_list([h._norm_for_sim(x["patient_narrative_akhir"]) for x in sub])

    openings = Counter(h._opening_5w(r["patient_narrative_akhir"]) for r in passed)
    ans_all = [r for r in rows if r["jawaban_mentah"]]
    lats = [float(r["latensi_ms"]) for r in ans_all]
    return {
        "counts": {
            "total": len(rows),
            "real": {"n": len(real), "dijawab": sum(1 for r in real if r["jawaban_mentah"]), "lolos_v3": sum(1 for r in real if r["lolos_v3"] in (True, "True")), "transport": dict(Counter(r["alasan_tolak_v3"] for r in real if r["kategori_gagal"] in ("jaringan", "timeout", "429", "JSON rusak"))), "val_rej": dict(Counter(r["alasan_tolak_v3"] for r in real if r["kategori_gagal"] == "validator"))},
            "sintetis": {"n": len(syn), "dijawab": sum(1 for r in syn if r["jawaban_mentah"]), "lolos_v3": sum(1 for r in syn if r["lolos_v3"] in (True, "True")), "transport": dict(Counter(r["alasan_tolak_v3"] for r in syn if r["kategori_gagal"] in ("jaringan", "timeout", "429", "JSON rusak"))), "val_rej": dict(Counter(r["alasan_tolak_v3"] for r in syn if r["kategori_gagal"] == "validator"))},
            "err_num": sum(1 for r in passed if r["error_angka_tanda_satuan"] != "0"),
            "lat_mean": round(statistics.mean(lats), 2) if lats else None,
            "lat_med": round(statistics.median(lats), 2) if lats else None,
            "lat_max": round(max(lats), 2) if lats else None,
        },
        "within_status": within,
        "vs_v1_template": _sim_vs_ref(passed, _ref_v1, "clinician_notes_akhir", "patient_narrative_akhir"),
        "vs_v2_template": _sim_vs_ref([r for r in passed if r["sintetis"] == "False"], _ref_v2, "clinician_notes_akhir", "patient_narrative_akhir"),
        "patient_openings_unique": len(openings),
        "patient_openings_top": openings.most_common(5),
    }


def main() -> int:
    api_key = h._read_gemini_key()
    if not api_key:
        print("ERROR: GEMINI_API_KEY kosong.", file=sys.stderr)
        return 1

    by_id = {c["pair_id"]: c for c in h.build_dataset()}
    cases = [by_id[pid] for pid in PILOT_ORDER_IDS]
    headers = {"Content-Type": "application/json", "x-goog-api-key": api_key}
    csv_rows, jsonl_rows = [], []

    with httpx.Client(timeout=10.0) as client:
        for idx, case in enumerate(cases):
            if idx > 0:
                time.sleep(1.0)
            plan = DISCOURSE_PLANS[idx % len(DISCOURSE_PLANS)]
            a0, at = float(case["a0_pct"]), float(case["at_pct"])
            da, pac = float(case["delta_a_pp"]), float(case["pac_pct"])
            badge, trend_status = case["badge"], case["trend_status"]
            facts = h.render_facts(a0, at, da, pac, trend_status)
            user_payload = {**h._user_payload_for(trend_status, badge), "discourse_plan": plan}
            body = h.build_gemini_request_body(PROMPT_SK4F, user_payload, 0.85)
            body["generationConfig"]["topP"] = 0.95

            jawaban_mentah, c_final, p_final = "", "", ""
            lolos_v3, alasan_v3, kategori_gagal = False, "", ""
            nav_source, err_num = "template_fallback", "-"
            tok_in: int | str = ""
            tok_out: int | str = ""
            raw_resp_obj: object = None
            hit_429 = False

            t0 = time.perf_counter()
            try:
                resp = client.post(h.GEMINI_URL, json=body, headers=headers)
                lat_ms = round((time.perf_counter() - t0) * 1000.0, 2)
                if resp.status_code == 429 or "quota" in resp.text.lower():
                    kategori_gagal, alasan_v3 = "429", f"http_{resp.status_code}"
                    raw_resp_obj = resp.text[:500]
                    hit_429 = True
                elif resp.status_code != 200:
                    kategori_gagal, alasan_v3 = "jaringan", f"http_{resp.status_code}"
                    raw_resp_obj = resp.text[:500]
                else:
                    raw_resp_obj = resp.json()
                    um = raw_resp_obj.get("usageMetadata") if isinstance(raw_resp_obj, dict) else None
                    if isinstance(um, dict):
                        tok_in, tok_out = um.get("promptTokenCount", ""), um.get("candidatesTokenCount", "")
                    try:
                        cands = raw_resp_obj.get("candidates") or []
                        content = ((cands[0].get("content") or {}).get("parts") or [])[0].get("text", "")
                        if not isinstance(content, str) or not content.strip():
                            raise ValueError("empty content")
                        jawaban_mentah = content
                        parsed = json.loads(content.strip())
                        c_raw, p_raw = parsed.get("clinician_notes"), parsed.get("patient_narrative")
                        ok_v3, r_v3 = h.validate_raw_hybrid_v3(c_raw, p_raw, badge)
                        lolos_v3, alasan_v3 = ok_v3, ("" if ok_v3 else r_v3)
                        if lolos_v3:
                            c_final = h.apply_facts(c_raw.strip(), facts)
                            p_final = h.apply_facts(p_raw.strip(), facts)
                            err_num = h.audit_rendered_narrative(c_final, p_final, a0, at, da, pac, badge)
                            nav_source = "llm_hybrid_sk4f"
                        else:
                            kategori_gagal = "validator"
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
                "plan_id": plan["plan_id"], "urutan": idx + 1, "patient": case["patient_id"], "pair": case["pair_id"],
                "status_tren": badge, "sintetis": case["sintetis"], "a0_pct": case["a0_pct"], "at_pct": case["at_pct"],
                "delta_a_pp": case["delta_a_pp"], "pac_pct": case["pac_pct"], "jawaban_mentah": jawaban_mentah,
                "clinician_notes_akhir": c_final, "patient_narrative_akhir": p_final, "lolos_v3": lolos_v3,
                "alasan_tolak_v3": alasan_v3, "narrative_source": nav_source, "kategori_gagal": kategori_gagal,
                "error_angka_tanda_satuan": err_num, "latensi_ms": f"{lat_ms:.2f}", "token_masuk": tok_in, "token_keluar": tok_out,
            }
            csv_rows.append(row)
            jsonl_rows.append({**row, "user_payload": user_payload, "raw_response": raw_resp_obj})
            with SK4F_CSV.open("w", newline="", encoding="utf-8") as f:
                w = csv.DictWriter(f, fieldnames=CSV_FIELDS)
                w.writeheader()
                w.writerows(csv_rows)
            with SK4F_JSONL.open("w", encoding="utf-8") as f:
                for item in jsonl_rows:
                    f.write(json.dumps(item, ensure_ascii=False) + "\n")
            print(f"[{idx + 1}/12] {plan['plan_id']} | {case['pair_id']} ({badge}) -> v3={lolos_v3} fail={kategori_gagal or 'ok'} err={err_num} ({alasan_v3 or '-'}) {lat_ms:.0f}ms", flush=True)
            if hit_429:
                print(f"[STOP_429] Berhenti di panggilan {idx + 1}/12", flush=True)
                break

    print("\n=== SK4F_SUMMARY ===")
    print(json.dumps(analyze_sk4f(csv_rows), indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
