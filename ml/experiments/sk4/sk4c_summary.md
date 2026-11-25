# Ringkasan SK-4c: Evaluasi Iterasi Prompt v2 pada Pasangan Longitudinal `split_v2`

## 1. Waktu, Model, & Konfigurasi Pengujian
- **Tanggal & Jam Eksekusi**: **25 November 2026**, pukul **`04:33:00Z – 04:33:18Z`** UTC (**`11:33:00 – 11:33:18 WIB`**)
- **Branch / Komit Dasar**: `ml-sk4c` (dibentuk dari `ml-sk4b` `20283e2`)
- **Konfigurasi Tetap (Tidak Diubah)**: `temperature = 0,3`, `max_output_tokens = 800`, `gemini_timeout_seconds = 10,0 dtk`, **`0` retry**, validator dan `FORBIDDEN_WORDS` tidak diubah.
- **Default Prompt di Kode (`config.py`, `docker-compose.yml`)**: tetap **`v1`** (`GEMINI_PROMPT_VERSION=v1`).
- **Verifikasi `pytest` Pasca-Perubahan Kode**: **`80 passed, 2 skipped, 0 failed`** (`82` terkumpul; [`pytest_sk4c.txt`](pytest_sk4c.txt)), termasuk 3 tes baru pada `backend/tests/test_prompt_versions.py` yang memastikan hash `PROMPT_V1` tidak berubah (`SHA-256 = 1bd66c4cb02cd1b9567c239d9d7e15327a1c5eae25ffc155642e5a56d8d26017`), seluruh contoh *few-shot* `PROMPT_V2` lolos validator, dan payload ke Gemini tetap 5 angka/tren tanpa PII pada `v1` maupun `v2`.
- **Sumber Data Masukan**: 19 pasangan kunjungan longitudinal uji `split_v2` (mode persentase `%`) yang dihitung langsung dari masker prediksi *checkpoint* `best_resnet34_unet_split_v2_seed2024.pth` (`ml/experiments/sk4/sk4c_eval_inputs.csv`).
- **Status Batas Kuota (`HTTP 429`)**: Eksekusi **dihentikan seketika pada panggilan ke-15** (`2026-11-25T04:33:18Z`) karena API mengembalikan **`http_429`** pada Kondisi A pasangan ke-8 (`P16T_1->P16T_3`, setelah 14 panggilan sebelumnya berjalan dalam rentang ~18 detik). Sesuai protokol penghentian seketika saat 429 dan protokol satu putaran, **7 pasangan pertama (14 panggilan: 7 Kondisi A + 7 Kondisi B)** selesai berpasangan penuh, panggilan ke-15 tercatat sebagai `http_429` di Kondisi A, pasangan ke-9 s.d. ke-19 tidak dijalankan, dan **Kondisi C (`gemini-3.5-flash` + `v2`) tidak dijalankan** (`0` panggilan).

---

## 2. Ringkasan Hasil per Kondisi

| Kondisi | Model | Prompt | Total Panggilan | `llm` Valid | `http_503` | `timeout` | `http_429` | `validator_rejected` | Dijawab Model *(non-503/timeout/429)* | Tingkat Lolos (`llm / dijawab`) | Tingkat Lolos (`llm / total`) |
|:--|:--|:--:|:--:|:--:|:--:|:--:|:--:|:--:|:--:|:--:|:--:|
| **A** | `gemini-3.5-flash-lite` | `v1` | `8` | **0** | 0 | 0 | 1 | 7 | `7` | **0,00%** (`0/7`) | **0,00%** (`0/8`) |
| **B** | `gemini-3.5-flash-lite` | `v2` | `7` | **7** | 0 | 0 | 0 | 0 | `7` | **100,00%** (`7/7`) | **100,00%** (`7/7`) |
| **C** | `gemini-3.5-flash` | `v2` | `0` | — | — | — | — | — | `0` | *(tidak dijalankan)* | *(tidak dijalankan)* |

---

## 3. Perbandingan Berpasangan Kondisi A vs Kondisi B

Dari 19 pasangan `split_v2`, **7 pasangan pertama** berhasil dievaluasi berpasangan pada **Kondisi A** (`gemini-3.5-flash-lite + v1`) dan **Kondisi B** (`gemini-3.5-flash-lite + v2`) dalam selang 1–2 detik per pasangan, sementara pasangan ke-8 terhenti di Kondisi A akibat `http_429`.

| # | Pasangan | Masukan (`A0` → `At`, `PAC`, Tren) | Kondisi A (`v1`) | Kondisi B (`v2`) |
|--:|:--|:--|:--|:--|
| 1 | `P10T_1->P10T_2` | `12,40% → 27,89%` (`PAC -124,92%`, `meningkat`) | **DITOLAK** (`kata_kunci_meningkat_hilang`) | **LOLOS (`llm`)** |
| 2 | `P10T_1->P10T_3` | `12,40% → 21,77%` (`PAC -75,56%`, `meningkat`) | **DITOLAK** (`kata_kunci_meningkat_hilang`) | **LOLOS (`llm`)** |
| 3 | `P10T_1->P10T_4` | `12,40% → 14,45%` (`PAC -16,53%`, `meningkat`) | **DITOLAK** (`kata_kunci_meningkat_hilang`) | **LOLOS (`llm`)** |
| 4 | `P10T_1->P10T_5` | `12,40% → 10,95%` (`PAC +11,69%`, `menurun`) | **DITOLAK** (`pac_klinisi_tanpa_tanda_plus`) | **LOLOS (`llm`)** |
| 5 | `P10T_1->P10T_6` | `12,40% → 2,44%` (`PAC +80,32%`, `menurun`) | **DITOLAK** (`pac_klinisi_tanpa_tanda_plus`) | **LOLOS (`llm`)** |
| 6 | `P15T_1->P15T_2` | `9,31% → 3,74%` (`PAC +59,83%`, `menurun`) | **DITOLAK** (`satuan_asing:cm`) | **LOLOS (`llm`)** |
| 7 | `P16T_1->P16T_2` | `19,84% → 17,98%` (`PAC +9,37%`, `menurun`) | **DITOLAK** (`pac_klinisi_tanpa_tanda_plus`) | **LOLOS (`llm`)** |
| 8 | `P16T_1->P16T_3` | `19,84% → 17,61%` (`PAC +11,24%`, `menurun`) | `http_429` *(berhenti seketika)* | *(tidak dijalankan)* |
| 9–19 | `P16T_4` s.d. `P25T_4` | 11 pasangan tersisa | *(tidak dijalankan)* | *(tidak dijalankan)* |

- **Ringkasan 7 pasangan tereksekusi penuh (A & B)**: Keduanya lolos = `0/7`; Hanya A lolos = `0/7`; **Hanya B lolos = `7/7`**; Keduanya ditolak = `0/7`.

---

## 4. Frekuensi Alasan `validator_rejected` per Kondisi

| Alasan Penolakan (`kategori_alasan`) | Kondisi A (`v1`, `n=8`) | Kondisi B (`v2`, `n=7`) | Kondisi C (`n=0`) |
|:--|--:|--:|--:|
| `validator_rejected:arah_tren_atau_format_pac_tidak_sesuai:kata_kunci_meningkat_hilang` | **3** | 0 | — |
| `validator_rejected:arah_tren_atau_format_pac_tidak_sesuai:pac_klinisi_tanpa_tanda_plus` | **3** | 0 | — |
| `validator_rejected:satuan_asing:cm` | **1** | 0 | — |
| **Total `validator_rejected`** | **7** | **0** | **—** |

**Pola penolakan berulang yang diamati pada Kondisi A (`v1`)**:
- Pada 3 kasus `meningkat` (`P10T_2..T4`), `v1` menulis frasa netral seperti `"ukuran luka berubah"` / `"perubahan sebesar"`, sehingga gagal pada aturan V9 (`kata_kunci_meningkat_hilang`).
- Pada 3 kasus `menurun` (`P10T_5`, `P10T_6`, `P16T_2`), `teks_ditolak_klinisi` tidak hanya menghilangkan tanda `+`, tetapi menulis `PAC -11,69%`, `PAC sebesar -80,32 %`, dan `PAC -9,37%` (keliru tanda negatif).
- Pada 1 kasus (`P15T_2`), `v1` menyisipkan `cm²` pada kedua narasi meskipun masukan berada dalam mode `%`.

---

## 5. Statistik Latensi Panggilan `llm` Saja

| Kondisi | Jumlah `llm` | Mean (ms) | Median (ms) | P95 (ms) | Min (ms) | Maks (ms) |
|:--|:--:|:--:|:--:|:--:|:--:|:--:|
| **A** (`3.5-flash-lite + v1`) | `0` | tidak ada panggilan llm | tidak ada panggilan llm | tidak ada panggilan llm | tidak ada panggilan llm | tidak ada panggilan llm |
| **B** (`3.5-flash-lite + v2`) | `7` | `1296,66` | `1239,75` | `1664,00` | `1050,27` | `1726,75` |
| **C** (`3.5-flash + v2`) | `0` | tidak ada panggilan llm | tidak ada panggilan llm | tidak ada panggilan llm | tidak ada panggilan llm | tidak ada panggilan llm |

---

## 6. Keterbatasan Evaluasi SK-4c
1. **Berhenti akibat `http_429` pada panggilan ke-15**: Hanya **7 dari 19 pasangan** yang terukur berpasangan (`A` vs `B`), 11 pasangan akhir belum tereksekusi (termasuk seluruh pasangan `Patient_22` dan `Patient_25` ber-baseline rendah `<2%`, maupun `P17`, `P18`, `P23`), dan **Kondisi C (`gemini-3.5-flash + v2`) tidak sempat dijalankan**.
2. **Hanya mode persentase (`%`)**: Mode kalibrasi `cm²` tidak dievaluasi pada SK-4c sehingga kepatuhan `PROMPT_V2` terhadap format `"satuan": "cm²"` belum teruji pada panggilan API asli.
3. **Telaah kualitas narasi tidak dilakukan di laporan ini**: Teks keluaran `llm` maupun `teks_ditolak_*` disimpan utuh pada `ml/experiments/sk4/sk4c_eval_results.csv` dengan kolom telaah manual (`fabrikasi`, `negasi`, `kausalitas`, `omisi`, `catatan`) dikosongkan.
