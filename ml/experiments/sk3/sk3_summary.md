# Ringkasan Pengujian SK-3: Logika Sistem dan Narasi (Tabel 3.7)

- **Branch / Komit Dasar**: `ml-sk3` (dibentuk dari `ml-sk2` HEAD `8b9a840`)
- **Lingkungan Uji**: `Python 3.12.16`, `pytest 9.2.0` (`woundai-backend` container + PostgreSQL `woundai_test`)
- **Perintah Eksekusi**:
  `docker compose run --rm --no-deps -e GEMINI_API_KEY="" -e RUN_REAL_GEMINI="" -v "${PWD}/backend/tests:/app/tests:ro" backend sh -c "python --version; pytest --version; pytest -v"`
- **Keluaran Mentah Pytest**: `ml/experiments/sk3/pytest_output.txt`
- **Ringkasan Eksekusi Penuh**: **77 tes terkumpul** (67 tes lama + 10 tes baru pada `backend/tests/test_sk3_cases.py`), hasil **75 PASSED, 2 SKIPPED, 0 FAILED** dalam **20,49 detik**. Dua tes yang di-skip adalah tes API Gemini asli (`test_37_real_gemini_api_call_manual` dan `test_c5_02_real_gemini_six_combinations_matrix`) karena `RUN_REAL_GEMINI` tidak diaktifkan.

---

## Ringkasan Kasus Uji K1–K10 (10/10 LULUS)

| ID | Kategori | Kondisi Masukan / Skenario | Hasil yang Diharapkan | Hasil Aktual (Terverifikasi Pytest) | Status | Tes Utama |
|:--|:--|:--|:--|:--|:--|:--|
| **K1** | Alur Draf | Unggah foto kunjungan 1 pasien baru (`A_t = 5,00%`, kunci API mock terpasang) | Tersimpan sebagai `draft`, `pac` & `delta_area` kosong, LLM tidak dipanggil | HTTP 201, `status="draft"`, `visit_index=None`, `area_pct=5.0`, `pac=None`, `delta_area=None`, `narrative_source=None`, `llm_calls=0` | **LULUS** | `test_k1_upload_first_visit_draft_no_pac_no_llm` |
| **K2** | Timpa Draf (Foto Ulang) | Unggah foto baru (`5,50%`) sebelum konfirmasi draf awal (`5,00%`) | Draf lama ditimpa/dihapus, hanya tersisa 1 draf aktif | ID baru menggantikan draf lama (`area_pct=5.5`), berkas lama terhapus, `GET /visits/{old}` → 404, `?status=draft` berisi 1 draf aktif | **LULUS** | `test_k2_reupload_overwrites_draft_single_active_draft` |
| **K3** | Baseline Kunjungan 1 | Konfirmasi kunjungan ke-1 (`A_0 = 5,00%`, kunci API mock terpasang) | `A_0` tersimpan permanen sebagai baseline, `pac` kosong, Gemini dilewati | HTTP 200, `status="final"`, `visit_index=1`, `area_pct=5.0`, `pac=None`, `narrative_source=None`, `llm_calls=0`, persisten pada `GET ?status=final` | **LULUS** | `test_k3_confirm_baseline_visit_persists_a0_skips_gemini` |
| **K4** | Perhitungan PAC & Tren | `A_0 = 5,00%`, `A_t = 3,50%` | `ΔA = -1,50 pp`, `PAC = +30,0%`, status `"Tren Menurun"` | `evaluate_pac_and_trend`: `-1.50`, `+30.0`, `"menurun"`; API `confirm`: `area_pct=3.5`, `delta_area=-1.5`, `pac=30.0`, `"Tren Menurun (Area Luka Mengecil)"` | **LULUS** | `test_k4_menurun_exact_values_and_mocked_llm` |
| **K5** | Perhitungan PAC & Tren | `A_0 = 5,00%`, `A_t = 4,90%` | `ΔA = -0,10 pp`, `PAC = +2,0%`, status `"Tren Stabil"` | `evaluate_pac_and_trend`: `-0.10`, `+2.0`, `"stabil"`; API `confirm`: `area_pct=4.9`, `delta_area=-0.1`, `pac=2.0`, `"Tren Stabil (Perubahan Minimal)"` | **LULUS** | `test_k5_stabil_exact_values_and_mocked_llm` |
| **K6** | Perhitungan PAC & Tren | `A_0 = 5,00%`, `A_t = 6,50%` | `ΔA = +1,50 pp`, `PAC = -30,0%`, status `"Tren Meningkat"` | `evaluate_pac_and_trend`: `+1.50`, `-30.0`, `"meningkat"`; API `confirm`: `area_pct=6.5`, `delta_area=1.5`, `pac=-30.0`, `"Tren Meningkat (Area Luka Membesar)"` | **LULUS** | `test_k6_meningkat_exact_values_and_mocked_llm` |
| **K7** | Batas Inklusif & *Floating-Point* | `A_0 = 10,00%`, `A_t = 9,50%` (`PAC = +5,0%`); batas `-5,0%`; kasus galat binary64 `(0,60; 0,57)` & `±5,000000001` | `PAC` tepat `±5,0%` tetap masuk `"Tren Stabil"` inklusif dan tahan artefak *floating-point* | API `(10,00; 9,50)` → `PAC=5.0` & API `(0,60; 0,57)` (binary64 mentah `5.000000000000004 > 5.0`) tetap `"Tren Stabil (Perubahan Minimal)"`; `classify(±5.000000001)` stabil; `5.00001` / `(10,00; 9,49)` → `"Tren Menurun"` | **LULUS** | `test_k7_boundary_five_percent_inclusive_and_floating_point_guard` |
| **K8** | Validasi Fakta Narasi | Respons Gemini simulasi memuat angka di luar input (`12,50%`, `14 hari`) | Anomali terdeteksi validator, narasi LLM ditolak, dialihkan ke `template_fallback` | HTTP 200, `narrative_source="template_fallback"`, narasi identik dengan `generate_fallback_narrative`, log mencatat `validator_rejected:angka_asing:`, persisten di DB | **LULUS** | `test_k8_simulated_gemini_foreign_number_anomaly_rejected_to_fallback` |
| **K9** | Ketahanan Timeout/Galat LLM | Gemini `ReadTimeout (>10 dtk)`, HTTP 503, dan JSON rusak/terpotong | Dialihkan ke `template_fallback`, kunjungan tetap tersimpan `final`, `narrative_source="template_fallback"` | Default timeout terverifikasi `10.0` dtk; ketiga mode gagal tetap menyimpan kunjungan `status="final"` + `narrative_source="template_fallback"` dan terkonfirmasi via `GET` | **LULUS** | `test_k9_gemini_timeout_over_10s_and_errors_fallback_persisted` |
| **K10** | Privasi Payload & Guard Kata Klinis | Kunjungan 2 dengan nama & lokasi pasien; audit body HTTP Gemini + audit konten narasi LLM & fallback | Payload hanya 5 field (`A0, A_t, delta_A, PAC, trend_status`), tanpa citra/PII; narasi bebas diagnosis, anjuran obat, `"membaik"`, `"sembuh"` | `contents[0].parts` hanya memuat JSON 5 kunci (tanpa `inlineData`/citra/RM/nama/lokasi); LLM terterima & 3 templat fallback bersih; respons berisikan `"diagnosis"`, `"resep"`, `"membaik"`, atau `"sembuh"` ditolak ke `template_fallback` | **LULUS** | `test_k10_gemini_http_payload_privacy_and_medical_word_guard` |

**Total lulus SK-3**: **10 / 10 kasus (`100%`)**.

---

## Temuan Audit Langkah 1 (Celah pada 65 Tes Lama & Penutupannya)

Audit baca terhadap seluruh 67 fungsi tes yang sudah ada (`backend/tests/test_patients_api.py`, `test_visits_api.py`, `test_phase3c_closing.py`, `test_calibration_api.py`, `test_patch_narrative_dimensions.py` — 65 aktif + 2 di-skip) menunjukkan seluruh alur utama sudah memiliki tes dasar, namun ditemukan beberapa celah verifikasi presisi/batas pada `K1`–`K10`:

1. **K1 (`test_13_upload_draft_creates_files_and_replaces_previous_draft`)**: Belum menegaskan secara eksplisit bahwa seluruh kolom longitudinal dan narasi pada draf bernilai `None` (`pac`, `delta_area`, `clinician_notes`, `patient_narrative`, `narrative_source`) serta belum memasang *spy* pada `request_gemini_api` saat kunci API aktif untuk membuktikan LLM tidak dipanggil ketika unggah draf.
2. **K2 (`test_13`)**: Memeriksa berkas lama terhapus dan `GET /visits/{old_id} -> 404`, tetapi belum memanggil `GET /api/v1/patients/{id}/visits?status=draft` setelah penimpaan untuk membuktikan tepat 1 draf aktif tersisa dengan angka `area_pct = 5,50%`.
3. **K3 (`test_14` & `test_32`)**: `test_14` memakai `gemini_api_key=""` sedangkan `test_32` memakai kunci API tiruan namun tidak memverifikasi ulang persistensi permanen `A_0 = 5,00%` melalui `GET /visits?status=final` beserta ketiadaan `pac`/`delta_area`.
4. **K4–K6 (`test_25`–`test_27` & `test_10`)**: `test_10` menguji pasangan angka berbeda (`10,0->9,7` dan `5,0->6,0`) sedangkan `test_25`–`test_27` hanya lewat API tanpa menguji fungsi murni `evaluate_pac_and_trend` langsung pada `(5,00; 3,50)`, `(5,00; 4,90)`, dan `(5,00; 6,50)`.
5. **K7 (`test_28_sk3_k7_confirm_exact_boundary_stabil`) — Celah Penting**: Hanya menguji `(10,00; 9,50)` yang kebetulan menghasilkan representasi binary64 persis `5.0`, sehingga belum membuktikan ketahanan terhadap galat *floating-point* nyata seperti `(0,60; 0,57)` di mana `((0.60 - 0.57) / 0.60) * 100.0 = 5.000000000000004 > 5.0` maupun batas simetris `-5,0%` dan nilai `±5,000000001`.
6. **K8–K9 (`test_29`, `test_30`, `test_c5_01`)**: `test_29` tidak mengecek ulang persistensi `narrative_source == "template_fallback"` lewat `GET /visits/{id}` beserta log alasan penolakan `validator_rejected:angka_asing:`; `test_30` tidak memverifikasi nilai parameter `timeout_seconds == 10.0` yang diterima `request_gemini_api` sekaligus persistensi DB untuk tiap mode gagal.
7. **K10 (`test_31_sk3_k10_gemini_payload_no_pii_and_forbidden_words`) — Celah Penting**:
   - `test_31` mengganti fungsi `request_gemini_api` itu sendiri sehingga belum mengaudit badan permintaan HTTP sesungguhnya yang dibangun oleh `request_gemini_api` (untuk memastikan tidak ada `inlineData`/`fileData` citra, nama pasien, atau kode RM dalam JSON HTTP ke Gemini).
   - `test_31` hanya memeriksa narasi *fallback* pada tren `"menurun"` setelah respons LLM ditolak, belum mengaudit narasi `llm` yang *lolos validasi* beserta ketiga templat *fallback* (`menurun`, `stabil`, `meningkat`), dan belum menguji penolakan eksplisit untuk kata `"diagnosis"` serta `"resep"` lewat jalur API `confirm`.

Seluruh celah di atas ditutup tanpa menyentuh kode produksi maupun tes lama melalui 10 fungsi tes baru pada `backend/tests/test_sk3_cases.py` (`test_k1_...` sampai `test_k10_...`).

---

## Catatan Keterbatasan (Limitations)

1. **Gemini API Di-mock Sepenuhnya**: Seluruh eksekusi SK-3 dilakukan dengan `RUN_REAL_GEMINI` nonaktif, `GEMINI_API_KEY=""`, dan penjaga pada `httpx.AsyncClient.post` yang menolak panggilan keluar ke `generativelanguage.googleapis.com`. Oleh karena itu, SK-3 membuktikan kebenaran deterministik alur draf/konfirmasi, rumus PAC/klasifikasi batas, konstruksi payload privasi HTTP, penanganan *timeout*/galat ke *template fallback*, serta penegakan aturan *validator* sisi backend—**bukan** tingkat kepatuhan stokastik model LLM Gemini asli terhadap `SYSTEM_PROMPT_TABEL_3_4`.
2. **Cakupan Deteksi Anjuran Obat pada Validator**: Secara deterministik, `validate_narrative_output` menolak kata terlarang dalam `FORBIDDEN_WORDS` (termasuk `"diagnosis"` di luar frasa `"bukan diagnosis medis"`, `"resep"`, `"infeksi"`, `"membaik"`, `"memburuk"`, `"sembuh"`, dan kalimat penenang) serta menolak dosis numerik melalui pemeriksaan `angka_asing` (mis. `500 mg` atau `2 kali`). Namun, saran obat non-numerik yang tidak memakai kata `"resep"` masih bergantung pada aturan ke-2 `SYSTEM_PROMPT_TABEL_3_4` dan pemeriksaan manual melalui lembar telaah `ml/experiments/sk3/sk3_narrative_review.csv`.
3. **Telaah Narasi Manual**: Evaluasi kualitas klinis kualitatif (kolom `fabrikasi`, `negasi`, `kausalitas`, `omisi`, `catatan`) disediakan kosong pada `ml/experiments/sk3/sk3_narrative_review.csv` untuk dinilai secara manual.
