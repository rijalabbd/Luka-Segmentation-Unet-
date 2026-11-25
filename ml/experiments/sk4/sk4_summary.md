# Ringkasan Pengujian SK-4: Fungsi dan Kecepatan Aplikasi Web (ISO/IEC 25010)

## 1. Lingkungan Pengujian
- **Branch / Komit Dasar**: `ml-sk4` (`63e48df`, dibentuk dari `ml-sk3` `4757053`) dan lanjutan Bagian C pada `ml-sk4b`
- **Perangkat Keras Host**:
  - CPU: `12th Gen Intel(R) Core(TM) i7-12700H`
  - RAM: `15,68 GB`
  - GPU: `NVIDIA GeForce RTX 3050 Laptop GPU` (4 GB VRAM) + `Intel(R) Iris(R) Xe Graphics`
- **Perangkat Lunak & Kontainer**:
  - Docker: `Docker version 29.4.3, build 055a478` (`Docker Compose v5.1.3`)
  - Backend: `Python 3.12.16`, `FastAPI 0.162.0`, `SQLAlchemy 2.1.8`, `PyTorch 2.15.0+cpu` (`woundai-backend`), `PostgreSQL 16-alpine` (`woundai_test` terisolasi untuk Bagian A/B)
  - Frontend: `woundai-frontend 0.1.0` (`Vue 3.5.13`, `Vite 6.2.0`, `Vue Router 4.5.0`)
  - Browser E2E: Google Chrome (`headless` via Playwright `1.65.1`) pada viewport `1280×800` dan `375×812`
- **Mode Inferensi**: **CPU** (`torch.cuda.is_available() == False`, `_MODEL_DEVICE = cpu`) dengan checkpoint `best_resnet34_unet_split_v2_seed2024.pth` (`588ef784257d`). Pembanding mode GPU tidak dijalankan karena citra Docker backend maupun PyTorch host terpasang sebagai build CPU (`torch 2.15.0+cpu` / `2.14.0+cpu`).
- **Dataset**: 27 citra uji LUTSeg `split_v2` (`Patient_10, 15, 16, 17, 18, 22, 23, 25`), di luar pasien demo (`is_demo=false`).

---

## 2. Bagian A: Uji Fungsi (`F1`–`F12`) — 12 / 12 LULUS

| ID | Langkah Uji | Hasil Aktual | Status |
|:--|:--|:--|:--|
| **F1** | Daftar pasien baru (`informed consent`) | HTTP `201`, pasien `RM-SK401` (`is_demo=false`) tercatat | **LULUS** |
| **F2** | Cari/pilih pasien lama | HTTP `200`/`200`, `RM-SK401` ditemukan di daftar & detail | **LULUS** |
| **F3** | Unggah foto kunjungan 1 → draf | HTTP `201`, `status=draft`, `area_pct=12,4%`, `pac=None`; *browser* `1280px`/`375px` bebas overflow | **LULUS** |
| **F4** | Foto Ulang (timpa draf) | HTTP `201`, draf lama `404`, tersisa 1 draf aktif (`27,89%`); tombol UI `#bDiscard`→`#doDiscard` berfungsi | **LULUS** |
| **F5** | Konfirmasi kunjungan 1 → baseline, tanpa Gemini | HTTP `200`, `status=final`, `visit_index=1`, `pac=None`, `narrative_source=None` | **LULUS** |
| **F6** | Unggah & konfirmasi kunjungan 2 → PAC, tren, 2 narasi | HTTP `200`, `At=21,77%`, `PAC=+21,94%`, `Tren Menurun (Area Luka Mengecil)`, `template_fallback` | **LULUS** |
| **F7** | Kalibrasi penggaris 2 titik (`Patient_17`) → $\text{cm}^2$ | `T1=37,36 cm²`, `T2=7,02 cm²`, `pac_basis=calibrated`, `pac_cm2=+81,21%`; UI menampilkan `37,4 cm²`→`7,0 cm²` | **LULUS** |
| **F8** | Riwayat pasien: grafik PAC & tabel kunjungan | HTTP `200`, urutan kronologis & grafik/tabel terender di `1280px` & `375px` | **LULUS** |
| **F9** | Hapus kunjungan terakhir (LIFO); tolak non-terakhir | `DELETE T1` ditolak `409`; `DELETE T2` berhasil `200`, tersisa `1` | **LULUS** |
| **F10** | Hapus seluruh data pasien | `DELETE /patients/RM-SK401` → `200`; `GET` ulang → `404` | **LULUS** |
| **F11** | Input tidak valid (`.txt`, `>10 MB`, tanpa berkas) | Ketiganya ditolak `422` dengan pesan jelas; `/api/v1/health` tetap `200` | **LULUS** |
| **F12** | Gemini gagal (kunci kosong) → fallback | HTTP `200`, `status=final`, `narrative_source=template_fallback`, kedua narasi terisi | **LULUS** |

- **Verifikasi Browser (`F3`–`F8`)**: Seluruh 10 *screenshot* (`f3_draft`, `f7_calibration`, `f5_baseline`, `f6_followup`, `f8_history` masing-masing pada `1280×800` dan `375×812` di `ml/experiments/sk4/screenshots/`) terekam dengan **`0` galat konsol** (`consoleErrors=[]`) dan **`0` horizontal overflow** pada kedua lebar layar.

---

## 3. Bagian B: Kecepatan Segmentasi CPU (27 Citra × 10 = 270 Panggilan Hangat)

- **Cold Start** (kontainer baru, termasuk pemuatan bobot model `.pth` 24,86 juta parameter ke RAM CPU):
  - End-to-end `POST /visits`: **`2807,81 ms`** (`2,81 detik`)
  - Inferensi model saja (`run_model_segmentation`): **`267,32 ms`**
- **Panggilan Hangat** (setelah 3 pemanasan yang dibuang, `n = 270`, seluruh `270/270` berstatus HTTP `201`):

| Metrik | Mean (ms) | Median (ms) | P95 (ms) | Min (ms) | Maks (ms) |
|:--|:--:|:--:|:--:|:--:|:--:|
| **End-to-end (`POST /visits`)** | `375,62` | `214,09` | `781,79` | `174,45` | `923,69` |
| **Inferensi model saja** | `149,18` | `107,05` | `262,20` | `77,99` | `312,53` |

*(Selisih antara waktu end-to-end dan waktu inferensi berasal dari pembacaan/validasi citra, penyimpanan PNG ke disk, dan transaksi `INSERT`/`DELETE` PostgreSQL. Data mentah di `ml/experiments/sk4/sk4_timing_raw.csv`.)*

---

## 4. Bagian C: Kecepatan & Kepatuhan Gemini API Asli (`K4/K5/K6 × 5`)

### 4.1 Pengaturan Umum & Alasan Penggantian Model
- **Konfigurasi tetap di seluruh pengujian**: `temperature = 0,3`, `max_output_tokens = 800`, `gemini_timeout_seconds = 10,0 dtk`, **`0` retry** (`generate_longitudinal_narrative` melakukan tepat 1 panggilan HTTP per permintaan). Payload hanya berisi 5 field numerik/tren tanpa citra maupun PII.
- **Alasan perubahan model**: Pada pengujian awal `gemini-3.5-flash` (24 Nov 2026), `14/15` panggilan mengalami *timeout* (`>10 dtk`). Pengecekan langsung ke Google Gemini API pada 25 Nov 2026 menunjukkan `gemini-2.0-flash` maupun `gemini-2.5-flash` tidak lagi tersedia bagi pengguna baru (`404`). Default `GEMINI_MODEL` di `backend/app/core/config.py` dan `docker-compose.yml` diganti menjadi `gemini-3.5-flash-lite`, dan `backend/app/services/narrative.py` mengecualikan nama model `"flash-lite"` dari pengiriman `thinkingConfig: {"thinkingBudget": 0}` (yang ditolak `400 INVALID_ARGUMENT` oleh varian *flash-lite*).
- **Verifikasi `pytest` pasca-ubah konfigurasi**: **`77 passed, 2 skipped, 0 failed`** (`79` terkumpul; output di `ml/experiments/sk4/pytest_after_model_change.txt`), termasuk 2 tes baru pada `backend/tests/test_gemini_model_config.py`.
- **Hasil *Probe* `gemini-2.5-flash-lite`** (`2026-11-25T04:00:12Z` / `11:00:12 WIB`, 1 panggilan ringan): **HTTP `404`** (`482,14 ms`), pesan Google API: *"This model models/gemini-2.5-flash-lite is no longer available to new users. Please update your code to use models/gemini-3.5-flash-lite for the latest features and improvements."* Karena tidak tersedia (`404`), batch `gemini-2.5-flash-lite` dilewati.

### 4.2 Waktu Pelaksanaan per Model & Batch
1. **`gemini-3.5-flash` (Batch 1)**: dijalankan `2026-11-24T17:04Z` (`~2026-11-25 00:04 WIB`); per panggilan `timestamp_utc` tidak terekam di CSV (`"tidak tercatat"`). Berkas: `sk4_gemini_latency_gemini-3.5-flash.csv`, `sk4_gemini_narrative_gemini-3.5-flash.csv`.
2. **`gemini-3.5-flash-lite` (Batch 1)**: dijalankan `2026-11-24T17:32:54Z–17:33:43Z` (`2026-11-25 00:32:54–00:33:43 WIB`); per panggilan `timestamp_utc` tidak terekam di CSV (`"tidak tercatat"`). Berkas: `sk4_gemini_latency_gemini-3.5-flash-lite_batch1.csv`, `sk4_gemini_narrative_gemini-3.5-flash-lite_batch1.csv`.
3. **`gemini-3.5-flash-lite` (Batch 2)**: dijalankan **`2026-11-25T04:00:26Z–04:00:46Z`** (`2026-11-25 11:00:26–11:00:46 WIB`), tiap panggilan mencatat `timestamp_utc`. Berkas: `sk4_gemini_latency_gemini-3.5-flash-lite_batch2.csv`, `sk4_gemini_narrative_gemini-3.5-flash-lite_batch2.csv`.

### 4.3 Ringkasan Hasil per Model & Batch ($N = 15$ panggilan per batch)

| Model & Batch | Waktu (UTC) | `llm` Valid | `http_503` | `timeout` (>10 dtk) | `validator_rejected` | Kategori Lain (`429`/`4xx`/`json_rusak`) |
|:--|:--|:--:|:--:|:--:|:--:|:--:|
| `gemini-3.5-flash` (Batch 1) | `2026-11-24T17:04Z` *(approx.)* | **1** | 0 | 14 | 0 | 0 |
| `gemini-3.5-flash-lite` (Batch 1) | `2026-11-24T17:32:54Z–17:33:43Z` | **0** | 8 | 2 | 5 | 0 |
| `gemini-3.5-flash-lite` (Batch 2) | `2026-11-25T04:00:26Z–04:00:46Z` | **5** | 0 | 0 | 10 | 0 |

### 4.4 Statistik Latensi Panggilan `llm` Saja (Tidak Menyertakan Fallback)

| Model & Batch | Jumlah `llm` | Mean (ms) | Median (ms) | P95 (ms) | Min (ms) | Maks (ms) |
|:--|:--:|:--:|:--:|:--:|:--:|:--:|
| `gemini-3.5-flash` (Batch 1) | `1` | `2236,14` | `2236,14` | `2236,14` | `2236,14` | `2236,14` |
| `gemini-3.5-flash-lite` (Batch 1) | `0` | tidak ada panggilan llm | tidak ada panggilan llm | tidak ada panggilan llm | tidak ada panggilan llm | tidak ada panggilan llm |
| `gemini-3.5-flash-lite` (Batch 2) | `5` | `1346,87` | `1272,69` | `1745,32` | `1136,25` | `1856,43` |

### 4.5 Daftar Semua Alasan `validator_rejected` Lintas Batch

| Alasan Penolakan (`kategori_alasan`) | `3.5-flash` (B1) | `3.5-flash-lite` (B1) | `3.5-flash-lite` (B2) | Total Lintas Batch |
|:--|--:|--:|--:|--:|
| `validator_rejected:arah_tren_atau_format_pac_tidak_sesuai:pac_klinisi_tanpa_tanda_plus` | 0 | 1 | 5 | **6** |
| `validator_rejected:satuan_asing:cm` | 0 | 2 | 3 | **5** |
| `validator_rejected:disclaimer_hilang:clinician_notes` | 0 | 1 | 1 | **2** |
| `validator_rejected:arah_tren_atau_format_pac_tidak_sesuai:kata_kunci_stabil_hilang` | 0 | 1 | 1 | **2** |
| **Total `validator_rejected`** | **0** | **5** | **10** | **15** |

*(Catatan telaah manual: kolom `fabrikasi`, `negasi`, `kausalitas`, `omisi`, `catatan` pada semua berkas `sk4_gemini_narrative_*.csv` dibiarkan kosong untuk diisi pada telaah manual oleh pengguna. Ringkasan ini tidak mengevaluasi kualitas isi narasi maupun menetapkan batch terbaik.)*

---

## 5. Keterbatasan SK-4
1. **Tidak ada pembanding GPU**: Lingkungan Docker backend dan Python host hanya memasang PyTorch CPU (`cuda=False`), sehingga seluruh angka Bagian B mencerminkan eksekusi CPU (`i7-12700H`).
2. **Ketergantungan ketersediaan & perilaku model API eksternal**: Model `gemini-2.0-flash`, `gemini-2.5-flash`, dan `gemini-2.5-flash-lite` mengembalikan `404` bagi API key baru pada saat pengujian (25 Nov 2026); `gemini-3.5-flash` didominasi `timeout` (`14/15`), sedangkan `gemini-3.5-flash-lite` menunjukkan variabilitas kondisi server (`8/15` HTTP `503` pada Batch 1 vs `0/15` pada Batch 2) serta penolakan validator berulang pada aturan tanda `+` PAC klinisi dan satuan `cm`.
3. **Skrip Uji**: Bagian A/B dijalankan lewat `ml/src/run_sk4.py` & `ml/src/run_sk4_browser.mjs`; Bagian C lanjutan dijalankan lewat `ml/src/run_sk4_part_c.py`.
