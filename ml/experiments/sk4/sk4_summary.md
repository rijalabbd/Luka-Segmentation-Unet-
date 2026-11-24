# Ringkasan Pengujian SK-4: Fungsi dan Kecepatan Aplikasi Web (ISO/IEC 25010)

## 1. Lingkungan Pengujian
- **Branch / Komit Dasar**: `ml-sk4` (dibentuk dari `ml-sk3` `4757053`)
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

## 4. Bagian C: Kecepatan & Keluaran Gemini Asli (`gemini-3.5-flash`)

- Dijalankan **15 panggilan** (3 tren `K4/K5/K6` × 5 pengulangan) dengan payload 5 angka/tren sesuai `build_gemini_user_prompt` (tanpa citra maupun PII) memakai konfigurasi model aktif `settings.gemini_model = "gemini-3.5-flash"` dan `gemini_timeout_seconds = 10,0 s`.
- **Hasil Pengukuran Nyata** (`ml/experiments/sk4/sk4_gemini_latency.csv`):
  - **`1 / 15` panggilan (`call_id=9`, `K6_meningkat`, rep 3)** berhasil mengembalikan narasi LLM valid (`narrative_source="llm"`) dalam **`2236,14 ms`** (`2,24 detik`).
  - **`14 / 15` panggilan lainnya** melewati batas waktu **`10,0 detik`** (`10126,26–10294,98 ms`) dan langsung beralih aman ke `template_fallback` (`reason=timeout`), membuktikan mekanisme ketahanan *timeout* aplikasi web berjalan sesuai rancangan meskipun latensi model eksternal tinggi.
  - Statistik agregat seluruh 15 panggilan: `mean = 9642,44 ms`, `median = 10146,41 ms`, `min = 2236,14 ms`, `max = 10294,98 ms`.
- **Catatan Konfigurasi / Temuan Bug Potensial**: `backend/app/core/config.py` dan `docker-compose.yml` saat ini memakai default `GEMINI_MODEL = "gemini-3.5-flash"`, berbeda dengan spesifikasi `AGENTS.md` / Tabel 3.4 (`gemini-2.0-flash`). Tingkat *timeout* `14/15` (>10 dtk) pada `gemini-3.5-flash` sangat mungkin berkaitan dengan karakteristik latensi/model *thinking* pada ID model tersebut dan dilaporkan apa adanya tanpa mengubah kode produksi.
- **Narasi Manual Review**: Contoh teks tersimpan di `ml/experiments/sk4/sk4_gemini_narrative.csv` (`rep=1`, seluruh kolom penilaian manual dikosongkan). Catatan: karena baris `rep=1` mengalami `timeout`, keenam baris tersebut berisi keluaran `template_fallback` yang dihasilkan saat panggilan `gemini-3.5-flash` *timeout*.

---

## 5. Keterbatasan SK-4
1. **Tidak ada pembanding GPU**: Lingkungan Docker backend dan Python host hanya memasang PyTorch CPU (`cuda=False`), sehingga seluruh angka Bagian B mencerminkan eksekusi CPU (`i7-12700H`).
2. **Bagian C memakai `gemini-3.5-flash` sesuai konfigurasi repo**: Sesuai instruksi untuk tidak mengubah kode produksi, pengukuran tidak diganti ke `gemini-2.0-flash`; hal ini menyebabkan hanya 1 dari 15 panggilan selesai di bawah batas 10 detik.
3. **Skrip Uji**: Dijalankan lewat `ml/src/run_sk4.py` dan `ml/src/run_sk4_browser.mjs`.
