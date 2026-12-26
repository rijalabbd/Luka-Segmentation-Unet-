import argparse
from collections import Counter
import csv
from difflib import SequenceMatcher
import hashlib
import json
import os
from pathlib import Path
import random
import re
import statistics
import sys
import time

import httpx

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "backend"))

from app.services.narrative import (  # noqa: E402
    _contains_forbidden_word,
    _has_meningkat_consultation_call,
    _has_required_disclaimer,
    generate_fallback_narrative,
    validate_narrative_output,
)

GATEWAY_URL = "https://weizerouter.web.id/v1/chat/completions"
GATEWAY_MODEL_ID = "wz/deepseek-v4-flash"
GEMINI_MODEL_ID = "gemini-3.5-flash-lite"
GEMINI_URL = f"https://generativelanguage.googleapis.com/v1beta/models/{GEMINI_MODEL_ID}:generateContent"
SHUFFLE_SEED = 2026
SK4_DIR = REPO_ROOT / "ml" / "experiments" / "sk4"
SK4C_INPUTS_CSV = SK4_DIR / "sk4c_eval_inputs.csv"
SK4C_RESULTS_CSV = SK4_DIR / "sk4c_eval_results.csv"
SK4E_INPUTS_CSV = SK4_DIR / "sk4e_eval_inputs.csv"
SK4E_ORDER_CSV = SK4_DIR / "sk4e_final_order.csv"

SYNTHETIC_STABIL_CASES = [
    {"pair_id": "SYN_STAB_1", "patient_id": "Synth_S1", "baseline_id": "S1T_1", "visit_id": "S1T_2", "a0_pct": "10.0", "at_pct": "9.8", "delta_a_pp": "-0.2", "pac_pct": "2.0", "badge": "stabil", "trend_status": "Tren Stabil (Perubahan Minimal)", "sintetis": "True"},
    {"pair_id": "SYN_STAB_2", "patient_id": "Synth_S2", "baseline_id": "S2T_1", "visit_id": "S2T_2", "a0_pct": "14.5", "at_pct": "14.85", "delta_a_pp": "0.35", "pac_pct": "-2.41", "badge": "stabil", "trend_status": "Tren Stabil (Perubahan Minimal)", "sintetis": "True"},
    {"pair_id": "SYN_STAB_3", "patient_id": "Synth_S3", "baseline_id": "S3T_1", "visit_id": "S3T_2", "a0_pct": "6.2", "at_pct": "5.95", "delta_a_pp": "-0.25", "pac_pct": "4.03", "badge": "stabil", "trend_status": "Tren Stabil (Perubahan Minimal)", "sintetis": "True"},
    {"pair_id": "SYN_STAB_4", "patient_id": "Synth_S4", "baseline_id": "S4T_1", "visit_id": "S4T_2", "a0_pct": "18.4", "at_pct": "19.1", "delta_a_pp": "0.7", "pac_pct": "-3.8", "badge": "stabil", "trend_status": "Tren Stabil (Perubahan Minimal)", "sintetis": "True"},
    {"pair_id": "SYN_STAB_5", "patient_id": "Synth_S5", "baseline_id": "S5T_1", "visit_id": "S5T_2", "a0_pct": "1.5", "at_pct": "1.54", "delta_a_pp": "0.04", "pac_pct": "-2.67", "badge": "stabil", "trend_status": "Tren Stabil (Perubahan Minimal)", "sintetis": "True"},
]
PILOT_PAIR_IDS = ("P10T_1->P10T_2", "P10T_1->P10T_5", "P22T_1->P22T_2", "SYN_STAB_1")

KNOWN_PLACEHOLDERS = ("[[A0]]", "[[AT]]", "[[DA]]", "[[PAC]]", "[[PAC_ABS]]")
CLINICIAN_REQUIRED = ("[[A0]]", "[[AT]]", "[[DA]]", "[[PAC]]")
PATIENT_REQUIRED = ("[[AT]]", "[[PAC_ABS]]")
PATIENT_REQUIRED_STABIL_V3 = ("[[AT]]",)

PLACEHOLDER_RE = re.compile(r"\[\[[^\]]*\]\]")
KNOWN_PH_RE = re.compile(r"\[\[(?:A0|AT|DA|PAC|PAC_ABS)\]\]", re.IGNORECASE)
DIGIT_RE = re.compile(r"[\d\u2080-\u2089\u00b2\u00b3\u00b9]")
FOREIGN_UNIT_RE = re.compile(r"\b(?:cm|mm|meter|inci|inch)\b|cm²|mm²", re.IGNORECASE)
GLUED_UNIT_RE = re.compile(r"[+-]\s*\[\[|\]\]\s*%")
DOUBLE_SIGN_RE = re.compile(r"(?:\+\+|--|\+-|-\+)")
CTX_TOKEN_RE = re.compile(r"\[\[(?:A0|AT|DA|PAC|PAC_ABS)\]\]|[a-zA-Z0-9\u00c0-\u024f]+|[.,;:]", re.IGNORECASE)

MORPHOLOGY_FORBIDDEN = (
    "tepi", "batas jaringan", "morfologi", "jaringan", "granulasi",
    "nekrotik", "slough", "eksudat", "infeksi", "warna", "kedalaman",
    "bengkak", "kemerahan", "nanah", "bau", "perdarahan", "eritema",
    "edema", "dasar luka", "kulit sekitar",
)

PROMPT_H1 = """Anda adalah asisten dokumentasi klinis untuk pemantauan longitudinal ulkus kusta.
Hasilkan keluaran HANYA berupa objek JSON valid (tanpa markdown) dengan tepat dua kunci: "clinician_notes" dan "patient_narrative".

Aturan Rancangan Hibrida (wajib dipatuhi):
1. DILARANG MENULIS ANGKA ATAU DIGIT APA PUN (termasuk 0-9, T1, T₁, A₀, jumlah hari, atau angka dalam kata/notasi) di kedua narasi. Gunakan HANYA penanda persis: [[A0]], [[AT]], [[DA]], [[PAC]], [[PAC_ABS]] sesuai daftar penanda yang dikirim.
2. Jangan menambahkan simbol %, +, -, "poin persentase", cm, cm², mm, meter, atau inci di sekitar penanda karena nilai dan satuannya sudah tercetak di dalam penanda.
3. "clinician_notes" (bahasa medis formal dan ringkas) WAJIB memuat masing-masing tepat satu kali penanda [[A0]], [[AT]], [[DA]], dan [[PAC]]. Selalu tempatkan kata "awal" atau "sebelumnya" di dekat [[A0]], pisahkan konteks [[AT]] sebagai luas saat ini/terkini (bukan di sebelah kata "awal"/"sebelumnya"), dan jangan menulis "selisih luas" tepat sebelum [[PAC]].
4. "patient_narrative" (bahasa Indonesia sederhana, hangat, dan empatik):
   - Untuk Tren Menurun atau Tren Meningkat: WAJIB memuat tepat satu kali [[AT]] dan tepat satu kali [[PAC_ABS]]. Dilarang memakai [[PAC]], [[DA]], atau [[A0]], dan jangan menulis "selisih luas" tepat sebelum [[PAC_ABS]].
   - Untuk Tren Stabil: WAJIB memuat tepat satu kali [[AT]] saja; DILARANG memakai [[PAC_ABS]], [[PAC]], [[DA]], atau [[A0]].
5. Bahasa observasional, tanpa diagnosis maupun resep: gunakan frasa seperti "terdeteksi mengecil", "terukur membesar", atau "relatif stabil". Dilarang keras memakai kata: membaik, memburuk, sembuh, infeksi, diagnosis (kecuali frasa "bukan diagnosis medis"), resep, tenang, jangan khawatir, tidak perlu cemas, baik-baik saja.
6. Kecocokan arah tren dan larangan kata berlawanan:
   - Tren Menurun: wajib memuat minimal satu dari (menurun, mengecil, penurunan, lebih kecil, berkurang) dan dilarang memuat (meningkat, membesar, perluasan, lebih besar, bertambah).
   - Tren Meningkat: wajib memuat minimal satu dari (meningkat, membesar, perluasan, lebih besar, bertambah), dilarang memuat (menurun, mengecil, penurunan, lebih kecil, berkurang), dan "patient_narrative" wajib memuat ajakan eksplisit berkonsultasi/periksakan/hubungi perawat, dokter, atau tenaga medis.
   - Tren Stabil: wajib memuat kata (stabil, tidak berubah, tidak terdeteksi perubahan) dan dilarang memuat kata penurunan atau pembesaran ukuran luka.
7. Disclaimer wajib di KEDUA narasi: jelaskan bahwa hasil merupakan estimasi visual sistem berdasarkan foto, bukan diagnosis medis, serta perlunya pemeriksaan oleh perawat, dokter, atau tenaga medis.
8. Variasikan kalimat pembuka dan susunan kalimat secara alami agar tidak memakai pembuka yang sama berulang-ulang."""

H2_EXAMPLES = [
    {
        "badge": "menurun",
        "trend_status": "Tren Menurun (Area Luka Mengecil)",
        "clinician_notes": "Evaluasi longitudinal menunjukkan luas awal [[A0]] menurun ke luas terkini [[AT]] (selisih [[DA]], PAC [[PAC]]). Hasil ini merupakan estimasi visual sistem berdasarkan foto, bukan diagnosis medis, sehingga pemeriksaan langsung oleh tenaga medis tetap diperlukan.",
        "patient_narrative": "Dari foto pemeriksaan terbaru, area luka terdeteksi lebih kecil dengan pengurangan sekitar [[PAC_ABS]], sehingga luas saat ini [[AT]] dari bidang foto. Hasil ini adalah estimasi visual sistem berdasarkan foto dan bukan diagnosis medis; tetap jadwalkan pemeriksaan rutin bersama perawat atau dokter.",
    },
    {
        "badge": "menurun",
        "trend_status": "Tren Menurun (Area Luka Mengecil)",
        "clinician_notes": "Catatan pemantauan berkala: dibandingkan pengukuran awal [[A0]], luas luka terkini berkurang menjadi [[AT]] (perubahan [[DA]]; PAC [[PAC]]). Penilaian ini bersifat estimasi visual berbasis foto, bukan diagnosis medis, dan wajib dikonfirmasi lewat pemeriksaan tenaga medis.",
        "patient_narrative": "Ukuran luka pada foto kali ini tampak mengecil sekitar [[PAC_ABS]] hingga luasnya kini berada di [[AT]]. Informasi ini merupakan estimasi visual berdasarkan foto, bukan diagnosis medis, jadi tetap lanjutkan pemeriksaan dengan dokter atau perawat.",
    },
    {
        "badge": "meningkat",
        "trend_status": "Tren Meningkat (Area Luka Membesar)",
        "clinician_notes": "Evaluasi longitudinal mencatat luas awal [[A0]] membesar ke luas terkini [[AT]] (selisih [[DA]], PAC [[PAC]]). Data ini adalah estimasi visual sistem berdasarkan foto, bukan diagnosis medis, dan memerlukan pemeriksaan klinis langsung oleh tenaga medis.",
        "patient_narrative": "Foto pemeriksaan kali ini menunjukkan area luka terukur lebih besar sekitar [[PAC_ABS]], dengan ukuran terkini [[AT]]. Hasil ini merupakan estimasi visual berdasarkan foto dan bukan diagnosis medis; segera konsultasi atau periksakan luka ke dokter atau perawat.",
    },
    {
        "badge": "meningkat",
        "trend_status": "Tren Meningkat (Area Luka Membesar)",
        "clinician_notes": "Pemantauan visual mengindikasikan peningkatan dari pengukuran awal [[A0]] menjadi luas saat ini [[AT]] (delta [[DA]], PAC [[PAC]]). Pengukuran ini hanya estimasi visual berbasis foto, bukan diagnosis medis, sehingga evaluasi tatap muka tenaga medis sangat dianjurkan.",
        "patient_narrative": "Berdasarkan foto terbaru, luas area luka bertambah sekitar [[PAC_ABS]] hingga mencapai ukuran saat ini [[AT]] dari bidang foto. Perlu diingat hasil ini sekadar estimasi visual foto dan bukan diagnosis medis; mohon segera hubungi perawat atau dokter untuk pemeriksaan langsung.",
    },
    {
        "badge": "stabil",
        "trend_status": "Tren Stabil (Perubahan Minimal)",
        "clinician_notes": "Pemantauan longitudinal memperlihatkan luas luka relatif stabil dari luas awal [[A0]] ke luas terkini [[AT]] (selisih [[DA]], PAC [[PAC]]). Nilai ini merupakan estimasi visual sistem berdasarkan foto, bukan diagnosis medis, dan tetap memerlukan pemeriksaan langsung tenaga medis.",
        "patient_narrative": "Pada foto pemeriksaan terbaru, area luka terpantau stabil dan tidak berubah berarti dengan luas saat ini [[AT]]. Hasil ini adalah estimasi visual berdasarkan foto, bukan diagnosis medis; tetap lakukan pemeriksaan berkala dengan perawat atau dokter.",
    },
    {
        "badge": "stabil",
        "trend_status": "Tren Stabil (Perubahan Minimal)",
        "clinician_notes": "Ringkasan tindak lanjut foto: kondisi ukuran luka tidak berubah bermakna dibandingkan pengamatan awal [[A0]] hingga luas terkini [[AT]] ([[DA]], PAC [[PAC]]). Angka tersebut adalah estimasi visual sistem dari foto, bukan diagnosis medis, dan perlu pemeriksaan langsung oleh tenaga medis.",
        "patient_narrative": "Pengukuran foto saat ini menunjukkan luas luka berada di angka [[AT]] yang relatif stabil dan tidak terdeteksi perubahan bermakna. Catatan ini hanyalah estimasi visual dari foto dan bukan diagnosis medis; silakan tetap kontrol dengan dokter atau perawat.",
    },
]


def _user_payload_for(trend_status: str, badge: str) -> dict:
    p_holders = list(PATIENT_REQUIRED_STABIL_V3) if badge == "stabil" else list(PATIENT_REQUIRED)
    return {
        "trend_status": trend_status,
        "placeholders_clinician": list(CLINICIAN_REQUIRED),
        "placeholders_patient": p_holders,
    }


_ex_blocks = "\n".join(
    f'- Masukan {json.dumps(_user_payload_for(ex["trend_status"], ex["badge"]), ensure_ascii=False)} ->\n'
    f'  {json.dumps({"clinician_notes": ex["clinician_notes"], "patient_narrative": ex["patient_narrative"]}, ensure_ascii=False)}'
    for ex in H2_EXAMPLES
)
PROMPT_H2 = PROMPT_H1 + "\n\nContoh keluaran valid dengan penanda (perhatikan keragaman gaya pembuka dan tanpa digit):\n" + _ex_blocks

CSV_FIELDS = [
    "kondisi", "temperature", "provider", "model", "prompt_sha256", "fewshot_sha256",
    "shuffle_seed", "urutan", "patient", "pair", "status_tren", "sintetis",
    "a0_pct", "at_pct", "delta_a_pp", "pac_pct",
    "jawaban_mentah", "clinician_notes_akhir", "patient_narrative_akhir",
    "lolos_lama", "alasan_tolak_lama", "lolos_v3", "alasan_tolak_v3",
    "narrative_source", "kategori_gagal", "error_angka_tanda_satuan",
    "latensi_ms", "token_masuk", "token_keluar",
]

PROMPT_V2_REF_EXAMPLES = {
    "menurun": {
        "clinician_notes": "Evaluasi Longitudinal (T₁ → Tₜ): Area luka terukur menurun dari 8,00% menjadi 6,00% (ΔA: -2,00 poin persentase, PAC: +25,00%). Hasil ini merupakan estimasi visual sistem berdasarkan foto, bukan diagnosis medis, dan memerlukan pemeriksaan langsung oleh tenaga medis.",
        "patient_narrative": "Berdasarkan hasil pengukuran foto, ukuran area luka terdeteksi lebih kecil dibandingkan pemeriksaan awal, yaitu berkurang sekitar 25,00% dengan luas saat ini 6,00% dari area foto. Hasil ini merupakan estimasi visual sistem berdasarkan foto, bukan diagnosis medis; tetap lakukan pemeriksaan dengan perawat atau dokter.",
    },
    "meningkat": {
        "clinician_notes": "Evaluasi Longitudinal (T₁ → Tₜ): Area luka terukur membesar dari 6,40% menjadi 8,96% (ΔA: +2,56 poin persentase, PAC: -40,00%). Hasil ini merupakan estimasi visual sistem berdasarkan foto, bukan diagnosis medis, dan memerlukan pemeriksaan langsung oleh tenaga medis.",
        "patient_narrative": "Berdasarkan hasil pengukuran foto, area luka terdeteksi lebih besar dibandingkan awal sekitar 40,00%, dengan luas saat ini 8,96% dari area foto. Hasil ini merupakan estimasi visual sistem berdasarkan foto, bukan diagnosis medis; segera konsultasikan kondisi luka kepada perawat atau dokter.",
    },
}


def _fmt_dec(value: float) -> str:
    return f"{value:.2f}".replace(".", ",")


def _fmt_signed(value: float) -> str:
    return f"{value:+.2f}".replace(".", ",")


def render_facts(a0: float, at: float, delta_a: float, pac: float, status: str = "") -> dict[str, str]:
    del status
    pac_str = f"{_fmt_dec(0.0)}%" if pac == 0 else f"{_fmt_signed(pac)}%"
    return {
        "[[A0]]": f"{_fmt_dec(a0)}%",
        "[[AT]]": f"{_fmt_dec(at)}%",
        "[[DA]]": f"{_fmt_signed(delta_a)} poin persentase",
        "[[PAC]]": pac_str,
        "[[PAC_ABS]]": f"{_fmt_dec(abs(pac))}%",
    }


def apply_facts(text: str, facts: dict[str, str]) -> str:
    return KNOWN_PH_RE.sub(lambda m: facts[m.group(0)], text)


def _validate_base(clinician_notes: str, patient_narrative: str, badge: str, stabil_forbids_pac_abs: bool) -> tuple[bool, str]:
    if not isinstance(clinician_notes, str) or not isinstance(patient_narrative, str):
        return False, "tipe_bukan_string"
    c_text, p_text = clinician_notes.strip(), patient_narrative.strip()
    if not c_text or not p_text:
        return False, "narasi_kosong"

    p_req = PATIENT_REQUIRED_STABIL_V3 if (stabil_forbids_pac_abs and badge == "stabil") else PATIENT_REQUIRED
    for label, text, req in (("clinician_notes", c_text, CLINICIAN_REQUIRED), ("patient_narrative", p_text, p_req)):
        found = PLACEHOLDER_RE.findall(text)
        unknown = [tok for tok in found if tok not in KNOWN_PLACEHOLDERS]
        if unknown:
            return False, f"penanda_tak_dikenal:{label}:{unknown[0]}"
        if label == "patient_narrative":
            if stabil_forbids_pac_abs and badge == "stabil" and "[[PAC_ABS]]" in found:
                return False, "pac_abs_terlarang_pada_stabil"
            if any(x in found for x in ("[[PAC]]", "[[DA]]", "[[A0]]")):
                bad_ph = next(x for x in ("[[PAC]]", "[[DA]]", "[[A0]]") if x in found)
                return False, f"penanda_salah_peran:{label}:{bad_ph}"
        missing = [tok for tok in req if tok not in found]
        if missing:
            return False, f"penanda_wajib_hilang:{label}:{missing[0]}"
        stripped = KNOWN_PH_RE.sub("", text)
        if "[[" in stripped or "]]" in stripped:
            return False, f"kurung_penanda_rusak:{label}"
        if DIGIT_RE.search(stripped):
            return False, f"digit_terlarang:{label}"
        if GLUED_UNIT_RE.search(text):
            return False, f"simbol_menempel_penanda:{label}"
        if FOREIGN_UNIT_RE.search(stripped):
            return False, f"satuan_asing:{label}"
        bad_word = _contains_forbidden_word(stripped)
        if bad_word is not None:
            return False, f"kata_terlarang:{label}:{bad_word}"
        if not _has_required_disclaimer(stripped):
            return False, f"disclaimer_hilang:{label}"

    combined = f"{c_text.lower()} {p_text.lower()}"
    if badge == "menurun":
        if not any(w in combined for w in ("menurun", "mengecil", "penurunan", "lebih kecil", "berkurang")):
            return False, "kata_kunci_menurun_hilang"
        opp = next((w for w in ("meningkat", "membesar", "perluasan", "lebih besar", "bertambah") if w in combined), None)
        if opp:
            return False, f"kata_berlawanan_pada_menurun:{opp}"
    elif badge == "meningkat":
        if not any(w in combined for w in ("meningkat", "membesar", "perluasan", "lebih besar", "bertambah")):
            return False, "kata_kunci_meningkat_hilang"
        opp = next((w for w in ("menurun", "mengecil", "penurunan", "lebih kecil", "berkurang") if w in combined), None)
        if opp:
            return False, f"kata_berlawanan_pada_meningkat:{opp}"
        if not _has_meningkat_consultation_call(p_text):
            return False, "ajakan_konsultasi_hilang:patient_narrative"
    elif badge == "stabil":
        if not any(w in combined for w in ("stabil", "tidak berubah", "tidak terdeteksi perubahan")):
            return False, "kata_kunci_stabil_hilang"
        opp_phrases = (
            "area luka terukur menurun", "area luka terukur meningkat", "terdeteksi lebih kecil",
            "terdeteksi lebih besar", "perluasan luas", "penurunan luas", "terdeteksi mengecil",
            "terukur membesar", "terukur mengecil", "terdeteksi membesar",
        )
        opp = next((w for w in opp_phrases if w in combined), None)
        if opp:
            return False, f"kata_berlawanan_pada_stabil:{opp}"
    return True, "ok"


def validate_raw_hybrid_lama(clinician_notes: str, patient_narrative: str, badge: str) -> tuple[bool, str]:
    return _validate_base(clinician_notes, patient_narrative, badge, stabil_forbids_pac_abs=False)


def _window_words(tokens: list[str], idx: int, stop_chars: set[str], radius: int = 6) -> tuple[list[str], list[str]]:
    left: list[str] = []
    for j in range(idx - 1, -1, -1):
        tok = tokens[j]
        if tok in stop_chars or KNOWN_PH_RE.fullmatch(tok):
            break
        if tok in {",", ":", ".", ";"}:
            continue
        left.append(tok)
        if len(left) >= radius:
            break
    left.reverse()
    right: list[str] = []
    for j in range(idx + 1, len(tokens)):
        tok = tokens[j]
        if tok in stop_chars or KNOWN_PH_RE.fullmatch(tok):
            break
        if tok in {",", ":", ".", ";"}:
            continue
        right.append(tok)
        if len(right) >= radius:
            break
    return left, right


def validate_raw_hybrid_v3(clinician_notes: str, patient_narrative: str, badge: str) -> tuple[bool, str]:
    ok, reason = _validate_base(clinician_notes, patient_narrative, badge, stabil_forbids_pac_abs=True)
    if not ok:
        return False, reason

    for label, text in (("clinician_notes", clinician_notes.strip()), ("patient_narrative", patient_narrative.strip())):
        low = text.lower()
        for word in MORPHOLOGY_FORBIDDEN:
            if re.search(rf"\b{re.escape(word)}\b", low):
                return False, f"kata_morfologi:{label}:{word}"

        found = PLACEHOLDER_RE.findall(text)
        for ph in KNOWN_PLACEHOLDERS:
            if found.count(ph) > 1:
                return False, f"penanda_duplikat:{label}:{ph}"

        tokens = CTX_TOKEN_RE.findall(low)
        for i, tok in enumerate(tokens):
            if tok == "[[a0]]":
                left, right = _window_words(tokens, i, {".", ";"})
                if "awal" not in (left + right) and "sebelumnya" not in (left + right):
                    return False, f"konteks_A0_tanpa_awal_atau_sebelumnya:{label}"
            elif tok == "[[at]]":
                left, right = _window_words(tokens, i, {".", ";", ",", ":"})
                if "awal" in (left + right) or "sebelumnya" in (left + right):
                    return False, f"konteks_AT_dekat_awal_atau_sebelumnya:{label}"
            elif tok in ("[[pac]]", "[[pac_abs]]"):
                left, _ = _window_words(tokens, i, {".", ";"})
                if "selisih luas" in " ".join(left):
                    return False, f"konteks_PAC_didahului_selisih_luas:{label}"
    return True, "ok"


def audit_rendered_narrative(c_final: str, p_final: str, a0: float, at: float, da: float, pac: float, badge: str) -> str:
    if "[[" in c_final or "]]" in c_final or "[[" in p_final or "]]" in p_final:
        return "sisa_kurung_penanda"
    if "%%" in c_final or "%%" in p_final:
        return "persen_ganda"
    if DOUBLE_SIGN_RE.search(c_final) or DOUBLE_SIGN_RE.search(p_final):
        return "tanda_ganda"
    ok, reason = validate_narrative_output(c_final, p_final, a0, at, da, pac, badge, unit="%")  # type: ignore[arg-type]
    return "0" if ok else reason


def build_dataset() -> list[dict]:
    base_rows = list(csv.DictReader(SK4C_INPUTS_CSV.open("r", encoding="utf-8")))
    assert len(base_rows) == 19
    all_rows = [{**r, "sintetis": "False"} for r in base_rows] + SYNTHETIC_STABIL_CASES
    fields = list(base_rows[0].keys()) + ["sintetis"]
    with SK4E_INPUTS_CSV.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(all_rows)
    return all_rows


def build_shuffled_cases(seed: int = SHUFFLE_SEED) -> list[dict]:
    all_rows = build_dataset()
    shuffled = [dict(r) for r in all_rows]
    random.Random(seed).shuffle(shuffled)
    ordered = [{"urutan": str(i + 1), "shuffle_seed": str(seed), **r} for i, r in enumerate(shuffled)]
    fields = ["urutan", "shuffle_seed"] + list(all_rows[0].keys())
    with SK4E_ORDER_CSV.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(ordered)
    return ordered


def _sha256(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _prompt_hashes() -> dict[str, tuple[str, str]]:
    h1_sha = _sha256(PROMPT_H1)
    h2_sha = _sha256(PROMPT_H2)
    ex_sha = _sha256(_ex_blocks)
    return {
        "H2_t03": (h2_sha, ex_sha),
        "H1_t03": (h1_sha, ""),
        "H2_t07": (h2_sha, ex_sha),
    }


def _read_gemini_key() -> str:
    val = os.environ.get("GEMINI_API_KEY", "").strip()
    if val:
        return val
    env_path = REPO_ROOT / ".env"
    if env_path.is_file():
        for line in env_path.read_text(encoding="utf-8").splitlines():
            s = line.strip()
            if s.startswith("GEMINI_API_KEY="):
                return s.split("=", 1)[1].strip().strip('"').strip("'")
    return ""


def build_gemini_request_body(sys_prompt: str, user_payload: dict, temp: float) -> dict:
    gen_cfg: dict = {
        "temperature": temp,
        "maxOutputTokens": 800,
        "responseMimeType": "application/json",
        "responseSchema": {
            "type": "OBJECT",
            "properties": {
                "clinician_notes": {"type": "STRING"},
                "patient_narrative": {"type": "STRING"},
            },
            "required": ["clinician_notes", "patient_narrative"],
        },
    }
    return {
        "systemInstruction": {"parts": [{"text": sys_prompt}]},
        "contents": [{"role": "user", "parts": [{"text": json.dumps(user_payload, ensure_ascii=False)}]}],
        "generationConfig": gen_cfg,
    }


def _norm_for_sim(text: str) -> str:
    s = re.sub(r"\b(?:T[₁ₜ1t]|A[₀0])\b", "<IDX>", text)
    s = re.sub(r"[+-]?\d+(?:[.,]\d+)?", "<NUM>", s)
    return re.sub(r"\s+", " ", s).strip()


def _jaccard3(a: str, b: str) -> float:
    wa, wb = a.split(), b.split()
    sa = {tuple(wa[i : i + 3]) for i in range(max(0, len(wa) - 2))}
    sb = {tuple(wb[i : i + 3]) for i in range(max(0, len(wb) - 2))}
    return (len(sa & sb) / len(sa | sb) * 100.0) if (sa and sb) else 0.0


def _opening_5w(text: str) -> str:
    words = re.findall(r"[a-zA-Z0-9\u00c0-\u024f]+", text.lower())
    return " ".join(words[:5])


def _compute_text_metrics(items: list[dict], ex_by_badge: dict[str, list[dict]], c_col: str, p_col: str) -> dict:
    within: dict[str, dict] = {}
    for st in ("menurun", "meningkat", "stabil"):
        sub = [x for x in items if x["status_tren"] == st]
        if len(sub) < 2:
            continue
        for field, col in (("clinician_notes", c_col), ("patient_narrative", p_col)):
            norms = [_norm_for_sim(it[col]) for it in sub]
            seqs, jacs = [], []
            for i in range(len(norms)):
                for j in range(i + 1, len(norms)):
                    seqs.append(SequenceMatcher(None, norms[i], norms[j]).ratio() * 100.0)
                    jacs.append(_jaccard3(norms[i], norms[j]))
            within[f"{st}|{field}"] = {
                "n_items": len(sub), "pairs": len(seqs),
                "seq_mean": round(statistics.mean(seqs), 2), "seq_min": round(min(seqs), 2), "seq_max": round(max(seqs), 2),
                "jac3_mean": round(statistics.mean(jacs), 2), "jac3_min": round(min(jacs), 2), "jac3_max": round(max(jacs), 2),
            }

    vs_ex: dict[str, dict] = {}
    if ex_by_badge:
        for field, col in (("clinician_notes", c_col), ("patient_narrative", p_col)):
            seqs, jacs, exact = [], [], 0
            for it in items:
                a = _norm_for_sim(it[col])
                cands = [_norm_for_sim(ex[field]) for ex in ex_by_badge.get(it["status_tren"], [])]
                if not cands:
                    continue
                best_seq = max(SequenceMatcher(None, a, b).ratio() * 100.0 for b in cands)
                best_jac = max(_jaccard3(a, b) for b in cands)
                seqs.append(best_seq)
                jacs.append(best_jac)
                if any(a == b for b in cands):
                    exact += 1
            if seqs:
                vs_ex[field] = {
                    "n": len(seqs), "exact": exact,
                    "seq_mean": round(statistics.mean(seqs), 2), "seq_min": round(min(seqs), 2), "seq_max": round(max(seqs), 2),
                    "jac3_mean": round(statistics.mean(jacs), 2), "jac3_min": round(min(jacs), 2), "jac3_max": round(max(jacs), 2),
                }

    openings = Counter(_opening_5w(it[p_col]) for it in items)
    return {
        "n": len(items),
        "within_status": within,
        "vs_fewshot": vs_ex,
        "patient_openings_unique": len(openings),
        "patient_openings_top": openings.most_common(5),
    }


def analyze_sk4c_v2() -> dict:
    inputs = {r["pair_id"]: r for r in csv.DictReader(SK4C_INPUTS_CSV.open("r", encoding="utf-8"))}
    rows = [
        {**r, "status_tren": inputs[r["pasangan"]]["badge"]}
        for r in csv.DictReader(SK4C_RESULTS_CSV.open("r", encoding="utf-8"))
        if r["kondisi"] == "B" and r["narrative_source"] == "llm"
    ]
    ex_map = {k: [v] for k, v in PROMPT_V2_REF_EXAMPLES.items()}
    return _compute_text_metrics(rows, ex_map, "teks_narasi_klinisi", "teks_narasi_pasien")


def analyze_sk4e(csv_path: Path) -> dict:
    rows = list(csv.DictReader(csv_path.open("r", encoding="utf-8")))
    ex_rendered: dict[str, list[dict]] = {}
    sample_nums = {"menurun": (8.0, 6.0, -2.0, 25.0), "meningkat": (6.4, 8.96, 2.56, -40.0), "stabil": (8.0, 7.76, -0.24, 3.0)}
    for ex in H2_EXAMPLES:
        a0, at, da, pac = sample_nums[ex["badge"]]
        facts = render_facts(a0, at, da, pac)
        ex_rendered.setdefault(ex["badge"], []).append({
            "clinician_notes": apply_facts(ex["clinician_notes"], facts),
            "patient_narrative": apply_facts(ex["patient_narrative"], facts),
        })

    summary: dict[str, dict] = {}
    for cond in ("H2_t03", "H1_t03", "H2_t07"):
        c_rows = [r for r in rows if r["kondisi"] == cond]
        if not c_rows:
            continue
        subsets = {}
        for lbl, syn_val in (("real", "False"), ("sintetis", "True"), ("all", None)):
            sub = c_rows if syn_val is None else [r for r in c_rows if r["sintetis"] == syn_val]
            ans = [r for r in sub if r["jawaban_mentah"] != ""]
            v3_pass = [r for r in ans if r["lolos_v3"] == "True"]
            lats = [float(r["latensi_ms"]) for r in ans]
            ex_arg = ex_rendered if cond.startswith("H2") else {}
            subsets[lbl] = {
                "n": len(sub), "dijawab": len(ans),
                "lolos_lama": sum(1 for r in ans if r["lolos_lama"] == "True"),
                "lolos_v3": len(v3_pass),
                "lama_only": sum(1 for r in ans if r["lolos_lama"] == "True" and r["lolos_v3"] == "False"),
                "val_rej_v3": dict(Counter(r["alasan_tolak_v3"] for r in ans if r["lolos_v3"] == "False")),
                "transport": dict(Counter(r["alasan_tolak_v3"] for r in sub if r["kategori_gagal"] in ("jaringan", "timeout", "429", "JSON rusak"))),
                "err_num": sum(1 for r in v3_pass if r["error_angka_tanda_satuan"] != "0"),
                "lat_mean": round(statistics.mean(lats), 2) if lats else None,
                "lat_med": round(statistics.median(lats), 2) if lats else None,
                "lat_max": round(max(lats), 2) if lats else None,
                "text_metrics_v3": _compute_text_metrics(v3_pass, ex_arg, "clinician_notes_akhir", "patient_narrative_akhir"),
            }
        summary[cond] = subsets
    return summary


def _self_test_examples() -> None:
    sample_nums = {"menurun": (10.0, 8.0, -2.0, 20.0), "meningkat": (8.0, 10.0, 2.0, -25.0), "stabil": (10.0, 9.8, -0.2, 2.0)}
    for ex in H2_EXAMPLES:
        ok, reason = validate_raw_hybrid_v3(ex["clinician_notes"], ex["patient_narrative"], ex["badge"])
        assert ok, f"H2 example failed v3 validator: {ex['badge']} -> {reason}"
        a0, at, da, pac = sample_nums[ex["badge"]]
        facts = render_facts(a0, at, da, pac, ex["trend_status"])
        err = audit_rendered_narrative(
            apply_facts(ex["clinician_notes"], facts),
            apply_facts(ex["patient_narrative"], facts),
            a0, at, da, pac, ex["badge"],
        )
        assert err == "0", f"H2 example failed post-render check: {ex['badge']} -> {err}"


def main() -> int:
    _self_test_examples()
    parser = argparse.ArgumentParser()
    parser.add_argument("--pilot", action="store_true", help="Jalankan Tahap 1 pilot (4 kasus: H1@0.3 dan H2@0.3)")
    parser.add_argument("--provider", choices=("gemini", "gateway"), default="gemini", help="Endpoint target")
    parser.add_argument("--analyze", default="", help="Hitung ringkasan & kemiripan dari CSV hasil")
    args = parser.parse_args()

    if args.analyze:
        print("=== SK4C_V2_RECOMPUTED ===")
        print(json.dumps(analyze_sk4c_v2(), indent=2, ensure_ascii=False))
        print("=== SK4E_ANALYSIS ===")
        print(json.dumps(analyze_sk4e(Path(args.analyze)), indent=2, ensure_ascii=False))
        return 0

    if args.provider == "gemini":
        api_key = _read_gemini_key()
        if not api_key:
            print("ERROR: GEMINI_API_KEY kosong di env/.env.", file=sys.stderr)
            return 1
        model_id = GEMINI_MODEL_ID
        url = GEMINI_URL
        headers = {"Content-Type": "application/json", "x-goog-api-key": api_key}
        out_stem = "sk4e_gemini_pilot" if args.pilot else "sk4e_gemini"
    else:
        api_key = os.environ.get("WEIZE_API_KEY", "").strip()
        if not api_key:
            print("ERROR: env WEIZE_API_KEY kosong.", file=sys.stderr)
            return 1
        model_id = GATEWAY_MODEL_ID
        url = GATEWAY_URL
        headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
        out_stem = "sk4e_pilot" if args.pilot else "sk4e"

    ordered_cases = build_shuffled_cases(SHUFFLE_SEED)
    if args.pilot:
        cases = [c for c in ordered_cases if c["pair_id"] in PILOT_PAIR_IDS]
        assert len(cases) == 4
        conditions = [("H1_t03", PROMPT_H1, 0.3), ("H2_t03", PROMPT_H2, 0.3)]
    else:
        cases = ordered_cases
        assert len(cases) == 24
        conditions = [("H2_t03", PROMPT_H2, 0.3), ("H1_t03", PROMPT_H1, 0.3), ("H2_t07", PROMPT_H2, 0.7)]

    out_csv = SK4_DIR / f"{out_stem}_results.csv"
    out_jsonl = SK4_DIR / f"{out_stem}_raw.jsonl"
    hashes = _prompt_hashes()

    csv_rows: list[dict] = []
    jsonl_rows: list[dict] = []
    first_call = True
    stop_all = False

    with httpx.Client(timeout=10.0) as client:
        for cond_name, sys_prompt, temp in conditions:
            if stop_all:
                break
            prompt_sha, fewshot_sha = hashes[cond_name]
            cond_done = 0
            for case in cases:
                if not first_call:
                    time.sleep(1.0)
                first_call = False

                a0, at = float(case["a0_pct"]), float(case["at_pct"])
                da, pac = float(case["delta_a_pp"]), float(case["pac_pct"])
                badge, trend_status = case["badge"], case["trend_status"]
                is_real = case["sintetis"] == "False"
                facts = render_facts(a0, at, da, pac, trend_status)
                user_payload = _user_payload_for(trend_status, badge)
                body = (
                    build_gemini_request_body(sys_prompt, user_payload, temp)
                    if args.provider == "gemini"
                    else {
                        "model": model_id,
                        "messages": [{"role": "system", "content": sys_prompt}, {"role": "user", "content": json.dumps(user_payload, ensure_ascii=False)}],
                        "temperature": temp, "max_tokens": 800, "reasoning_effort": "none",
                    }
                )

                jawaban_mentah, c_final, p_final = "", "", ""
                lolos_lama: bool | str = "" if not is_real else False
                alasan_lama = ""
                lolos_v3, alasan_v3 = False, ""
                kategori_gagal, nav_source, err_num = "", "template_fallback", "-"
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
                        if is_real:
                            alasan_lama = alasan_v3
                        raw_resp_obj = resp.text[:500]
                        hit_429 = True
                    elif resp.status_code != 200:
                        kategori_gagal, alasan_v3 = "jaringan", f"http_{resp.status_code}"
                        if is_real:
                            alasan_lama = alasan_v3
                        raw_resp_obj = resp.text[:500]
                    else:
                        raw_resp_obj = resp.json()
                        if args.provider == "gemini":
                            um = raw_resp_obj.get("usageMetadata") if isinstance(raw_resp_obj, dict) else None
                            if isinstance(um, dict):
                                tok_in, tok_out = um.get("promptTokenCount", ""), um.get("candidatesTokenCount", "")
                            try:
                                cands = raw_resp_obj.get("candidates") or []
                                parts = ((cands[0].get("content") or {}).get("parts") or [])
                                content = parts[0].get("text", "")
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
                            if not isinstance(parsed, dict):
                                raise ValueError("JSON bukan objek")
                            c_raw = parsed.get("clinician_notes")
                            p_raw = parsed.get("patient_narrative")
                            if is_real:
                                ok_lama, r_lama = validate_raw_hybrid_lama(c_raw, p_raw, badge)  # type: ignore[arg-type]
                                lolos_lama, alasan_lama = ok_lama, ("" if ok_lama else r_lama)
                            ok_v3, r_v3 = validate_raw_hybrid_v3(c_raw, p_raw, badge)  # type: ignore[arg-type]
                            lolos_v3, alasan_v3 = ok_v3, ("" if ok_v3 else r_v3)
                            if lolos_v3:
                                c_final = apply_facts(c_raw.strip(), facts)  # type: ignore[union-attr]
                                p_final = apply_facts(p_raw.strip(), facts)  # type: ignore[union-attr]
                                err_num = audit_rendered_narrative(c_final, p_final, a0, at, da, pac, badge)
                                nav_source = "llm_hybrid"
                            else:
                                kategori_gagal = "validator"
                        except (ValueError, json.JSONDecodeError, KeyError, TypeError, IndexError) as exc:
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
                    c_final, p_final, _ = generate_fallback_narrative(a0, at, da, pac, badge, unit="%")  # type: ignore[arg-type]

                cond_done += 1
                row = {
                    "kondisi": cond_name, "temperature": temp, "provider": args.provider, "model": model_id,
                    "prompt_sha256": prompt_sha, "fewshot_sha256": fewshot_sha,
                    "shuffle_seed": SHUFFLE_SEED, "urutan": case["urutan"],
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
                csv_rows.append(row)
                jsonl_rows.append({**row, "facts": facts, "user_payload": user_payload, "raw_response": raw_resp_obj})
                with out_csv.open("w", newline="", encoding="utf-8") as f:
                    w = csv.DictWriter(f, fieldnames=CSV_FIELDS)
                    w.writeheader()
                    w.writerows(csv_rows)
                with out_jsonl.open("w", encoding="utf-8") as f:
                    for item in jsonl_rows:
                        f.write(json.dumps(item, ensure_ascii=False) + "\n")
                print(
                    f"[{len(csv_rows)}] {cond_name} #{case['urutan']} {case['pair_id']} ({badge}) -> lama={lolos_lama} v3={lolos_v3} fail={kategori_gagal or 'ok'} err={err_num} ({alasan_v3 or '-'}) {lat_ms:.0f}ms",
                    flush=True,
                )
                if hit_429:
                    print(f"[STOP_429] {cond_name} dihentikan pada urutan {cond_done}/{len(cases)} ({alasan_v3})", flush=True)
                    stop_all = True
                    break

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
