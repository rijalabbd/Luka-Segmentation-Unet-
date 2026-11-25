# Indeks Pemetaan Tabel & Gambar Bab 4 ke Berkas Sumber Eksperimen

Berkas ini memetakan setiap subbab, tabel, dan gambar pada Bab 4 (`bab4/BAB4_DRAF.md` & buku PA) ke berkas sumber hasil eksperimen yang telah terverifikasi di repositori.

| Subbab / Elemen Bab 4 | Skenario | Berkas Sumber Utama | Berkas Pendukung / Figur |
|:--|:--|:--|:--|
| **4.1–4.5** Parameter, Data Uji, Lingkungan | Umum | `bab4/BAB4_DRAF.md`, `ml/data/splits/split_v2.json` | `ml/experiments/sk4/sk4_summary.md` |
| **4.6.1** Tabel 4.4–4.6 & Gambar 4.1 | **SK-1** | `ml/experiments/sk1_summary.md`, `ml/experiments/sk1_per_image.csv` | `bab4/figures/gambar_4_1_dice_sk1.png`, `ml/experiments/*/result.json` |
| **4.6.2** Tabel 4.7–4.8 & Gambar 4.2–4.5 | **SK-2a** | `ml/experiments/sk2/sk2_summary.md`, `ml/experiments/sk2/sk2a_per_image.csv` | `bab4/figures/overlay_{P10T_2,P17T_1,P22T_1,P23T_1}.png`, `ml/experiments/sk2/figures/` |
| **4.6.3** Tabel 4.9–4.10 | **SK-2b** | `ml/experiments/sk2/sk2_summary.md`, `ml/experiments/sk2/sk2b_per_pair.csv` | `ml/src/run_sk2b.py` (cek via `bab4/CATATAN_ANGKA.md`) |
| **4.6.4** Tabel 4.11–4.13 | **SK-2c** | `ml/experiments/sk2/sk2_summary.md`, `ml/experiments/sk2/sk2c_per_image.csv`, `ml/experiments/sk2/sk2c_per_pair.csv` | `ml/experiments/sk2/sk2c_check_{c1_subset,c2_padding,c3_boundary}.csv`, `ml/experiments/sk2/figures/sk2c_*.png` |
| **4.6.5** Tabel 4.14–4.17 | **SK-2d** | `ml/experiments/sk2/sk2_summary.md`, `ml/experiments/sk2/sk2d_per_image.csv`, `ml/experiments/sk2/sk2d_per_pair.csv` | `ml/experiments/sk2/sk2d_calibration_points.csv`, `ml/experiments/sk2/sk2d_simulasi_jarak.csv`, `ml/experiments/sk2/sk2d_jitter.csv`, `ml/experiments/sk2/figures/sk2d_check_*.png` |
| **4.6.6** Tabel Kasus Uji K1–K10 & Telaah Narasi | **SK-3** | `ml/experiments/sk3/sk3_summary.md`, `ml/experiments/sk3/sk3_results.csv` | `ml/experiments/sk3/pytest_output.txt`, `ml/experiments/sk3/sk3_narrative_review.csv`, `backend/tests/test_sk3_cases.py` |
| **4.6.7** Tabel Uji Fungsi F1–F12, Kecepatan Segmentasi & Latensi Gemini | **SK-4 / SK-4b** | `ml/experiments/sk4/sk4_summary.md`, `ml/experiments/sk4/sk4_functional.csv`, `ml/experiments/sk4/sk4_timing_summary.md` | `ml/experiments/sk4/sk4_timing_raw.csv`, `ml/experiments/sk4/sk4_gemini_latency_gemini-3.5-flash.csv`, `ml/experiments/sk4/sk4_gemini_narrative_gemini-3.5-flash.csv`, `ml/experiments/sk4/sk4_gemini_latency_gemini-3.5-flash-lite_batch1.csv`, `ml/experiments/sk4/sk4_gemini_narrative_gemini-3.5-flash-lite_batch1.csv`, `ml/experiments/sk4/sk4_gemini_latency_gemini-3.5-flash-lite_batch2.csv`, `ml/experiments/sk4/sk4_gemini_narrative_gemini-3.5-flash-lite_batch2.csv`, `ml/experiments/sk4/pytest_after_model_change.txt`, `ml/experiments/sk4/screenshots/*.png`, `ml/src/run_sk4.py`, `ml/src/run_sk4_browser.mjs`, `ml/src/run_sk4_part_c.py` |
| **4.6.8** Keterbacaan Narasi oleh Tenaga Medis | **SK-5** | *(Belum dijalankan — opsional)* | — |
