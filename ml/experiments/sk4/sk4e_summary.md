# Ringkasan SK-4e FINAL: Rancangan Hibrida pada `gemini-3.5-flash-lite` Resmi

## 1. Konfigurasi, Hash Terkunci, & Pengurutan
- **Model & Endpoint**: `gemini-3.5-flash-lite` via Google Generative Language API resmi (`temperature` `0.3` / `0.7`, `maxOutputTokens=800`, `timeout=10s`, `0` retry, jeda `1 dtk` berurutan, tanpa `thinkingConfig`).
- **Perbandingan dengan SK-4e Gateway**: Uji pada gateway pihak ketiga (`wz/deepseek-v4-flash`) terpisah pada `sk4e_results.csv` (berlabel *via gateway pihak ketiga, identitas model tidak terverifikasi*); berkas `sk4e_gemini_results.csv` dan laporan ini khusus menguji API resmi Google.
- **Data (`24` kasus, urutan acak `seed=2026` di `sk4e_final_order.csv`)**: `19` pasangan uji nyata (`12` `menurun`, `7` `meningkat`) dan `5` kasus **`stabil` sintetis** (`SYN_STAB_1` s.d. `SYN_STAB_5`, termasuk `SYN_STAB_5` dengan $A_0 = 1{,}50\% < 2\%$).
- **Hash SHA-256 Terkunci**:
  - `H2_t03` & `H2_t07`: `prompt_sha256 = f2ef28057d3a8a986858e157c4d56af434bde5b2f72689c2c020a2511d05d177`, `fewshot_sha256 = 9c0b76dd8aa3b9612607a5c5cac643fa571af65aba39c1fcc2bea10b53c0c1bb`.
  - `H1_t03`: `prompt_sha256 = 2b2c3a69c0e6ea687a80c3e7671006969213c31e8d974bca9aa9cf7758358670`, `fewshot_sha256 = ""` (0-shot).
- **Perubahan `PROMPT_H1` (Pilot Gateway -> Tahap 2 / Final)**: Ya, berubah pada butir 1 (`"sesuai daftar penanda yang dikirim"`), butir 3 (kewajiban tepat satu kali per penanda + aturan konteks `[[A0]]`/`[[AT]]`/`[[PAC]]`), dan butir 4 (pemisahan aturan `stabil` yang melarang `[[PAC_ABS]]`). Daftar kata terlarang morfologi tidak dimasukkan ke `PROMPT_H1`.

---

## 2. Ringkasan Hasil per Kondisi (Real vs Sintetis & Transpor vs Validator Dipisah)

| Kondisi | Subset | Target ($n$) | Dijawab Model | `lolos_lama` *(real saja)* | `lolos_v3` | Lolos Lama & Ditolak v3 | Gagal Validator v3 | Gagal Transpor (`503` / `timeout`) | Error Angka/Tanda/Satuan | Latensi ms (mean / median / maks) |
|---|---|---:|---:|---:|---:|---:|---|---|---:|---|
| **`H2_t03`** | **Real** | 19 | 13 | 13/13 *(100%)* | **13/13 *(100%)*** | 0 | 0 | 2 `http_503`, 4 `timeout_10s` | **0** | 2101,98 / 1747,22 / 5861,96 |
| **`H2_t03`** | **Sintetis `stabil`** | 5 | 1 | `—` | **1/1 *(100%)*** | `—` | 0 | 3 `http_503`, 1 `timeout_10s` | **0** | 2328,74 / 2328,74 / 2328,74 |
| **`H1_t03`** | **Real** | 19 | 5 | 4/5 *(80%)* | **4/5 *(80%)*** | 0 | 1 (`disclaimer_hilang:clinician_notes`) | 12 `http_503`, 2 `timeout_10s` | **0** | 2559,28 / 1654,82 / 6150,05 |
| **`H1_t03`** | **Sintetis `stabil`** | 5 | 3 | `—` | **3/3 *(100%)*** | `—` | 0 | 1 `http_503`, 1 `timeout_10s` | **0** | 1877,81 / 1722,84 / 2215,84 |
| **`H2_t07`** | **Real** | 19 | 9 | 9/9 *(100%)* | **9/9 *(100%)*** | 0 | 0 | 9 `http_503`, 1 `timeout_10s` | **0** | 1844,03 / 1597,87 / 4096,18 |
| **`H2_t07`** | **Sintetis `stabil`** | 5 | 1 | `—` | **1/1 *(100%)*** | `—` | 0 | 2 `http_503`, 2 `timeout_10s` | **0** | 1622,84 / 1622,84 / 1622,84 |

- **Total gabungan 72 panggilan**: `0` `http_429`, `40` gagal transpor (`29` `http_503`, `11` `timeout_10s`), `32` dijawab model (`31/32` = **96,88%** lolos Validator v3; `1/32` ditolak karena `clinician_notes` pada `H1_t03 P23T_1->P23T_2` menghilangkan kata `"foto"` pada disclaimer).
- **Kepatuhan angka**: **`0` kesalahan angka/tanda/satuan** di seluruh `31/31` narasi lolos.
- **Kasus `lolos_lama=True` tetapi `lolos_v3=False` pada kasus real**: **`0` kasus** (`gemini-3.5-flash-lite` tidak menghasilkan klaim morfologi maupun pelanggaran konteks penanda pada seluruh `26` kasus real yang terjawab).

---

## 3. Variasi Bahasa Dibanding SK-4c `v2` (Metode `_norm_for_sim` Identik)

| Kondisi (Keluaran Lolos) | $n$ | Kemiripan vs Contoh *Few-Shot* (`clinician` / `patient`) | Antarnarasi `menurun` (`clinician` / `patient`) | Antarnarasi `meningkat` (`clinician` / `patient`) | Antarnarasi `stabil` sintetis (`clinician` / `patient`) | Pembuka 5 Kata Unik `patient_narrative` |
|---|---:|---|---|---|---|---|
| **SK-4c `v2` (`3.5-flash-lite`)** | 16 *(real)* | **99,58%** / **99,72%** *(12/16 & 14/16 identik)* | 98,97% / 98,99% | 99,64% / 100,00% | `—` | **2 / 16** *(9 + 7)* |
| **SK-4e `H2_t03` (semua)** | 14 *(13 real + 1 sin)* | **70,79%** / **78,98%** *(3/14 & 4/14 identik)* | 55,52% / 58,76% *(real)* | 59,69% / 39,90% *(real)* | `—` *(n=1)* | **11 / 14** *(10/13 real)* |
| **SK-4e `H1_t03` (semua)** | 7 *(4 real + 3 sin)* | `—` *(0-shot)* | 46,95% / 24,42% *(real)* | `—` *(n=0 terjawab)* | 39,65% / 21,51% *(sintetis)* | **7 / 7** *(100% unik)* |
| **SK-4e `H2_t07` (semua)** | 10 *(9 real + 1 sin)* | **57,98%** / **71,63%** *(2/10 & 3/10 identik)* | 54,27% / 67,68% *(real)* | 31,63% / 27,89% *(real)* | `—` *(n=1)* | **6 / 10** *(5/9 real)* |

---

## 4. Tiga Contoh Narasi Akhir yang Lolos Validator v3 (`err=0`)

1. **`H2_t03` | `P10T_1->P10T_2` (`meningkat`, data nyata)**:
   - **Klinisi**: "Pemantauan visual mengindikasikan peningkatan dari pengukuran awal 12,40% menjadi luas saat ini 27,89% dengan selisih +15,49 poin persentase dan PAC -124,92%. Pengukuran ini hanya estimasi visual berbasis foto, bukan diagnosis medis, sehingga evaluasi tatap muka tenaga medis sangat dianjurkan."
   - **Pasien**: "Berdasarkan foto terbaru, luas area luka bertambah sekitar 124,92% hingga mencapai ukuran saat ini 27,89% dari bidang foto. Perlu diingat hasil ini sekadar estimasi visual foto dan bukan diagnosis medis; mohon segera hubungi perawat atau dokter untuk pemeriksaan langsung."
2. **`H1_t03` | `P10T_1->P10T_5` (`menurun`, data nyata)**:
   - **Klinisi**: "Evaluasi ulkus kusta mencatat luas awal pada 12,40% dan luas terkini sebesar 10,95%. Analisis menunjukkan perubahan sebesar -1,45 poin persentase dengan persentase perubahan area sebesar +11,69%. Catatan ini adalah estimasi visual sistem berdasarkan foto dan bukan diagnosis medis, serta memerlukan pemeriksaan langsung oleh tenaga medis."
   - **Pasien**: "Berdasarkan foto yang diamati, area luka kusta Anda saat ini berukuran 10,95% dan terdeteksi mengecil sebanyak 11,69%. Informasi ini merupakan estimasi visual sistem berdasarkan foto dan bukan diagnosis medis. Sangat disarankan untuk memeriksakan kondisi ini kepada perawat, dokter, atau tenaga medis profesional."
3. **`H2_t07` | `SYN_STAB_4` (`stabil`, **sintetis**)**:
   - **Klinisi**: "Pengamatan klinis mendapati area ulkus kusta dari pengukuran sebelumnya 18,40% hingga luas terkini 19,10% menunjukkan kondisi yang relatif stabil tanpa pergerakan bermakna (delta +0,70 poin persentase, PAC -3,80%). Catatan ini merupakan estimasi visual sistem berdasarkan foto, bukan diagnosis medis, dan memerlukan konfirmasi melalui pemeriksaan langsung oleh tenaga medis."
   - **Pasien**: "Berdasarkan foto yang diambil, area luka terpantau stabil dan tidak menunjukkan perubahan ukuran dengan luas saat ini 19,10%. Informasi ini hanyalah estimasi visual sistem dari foto dan bukan diagnosis medis; silakan tetap jadwalkan pemeriksaan rutin dengan perawat atau dokter."

---

## 5. Keterbatasan
1. **Tingginya gangguan transpor Google malam hari (`40/72` gagal `http_503` / `timeout_10s`)**: meskipun tidak ada `429`, sampel yang terjawab di `H1_t03` hanya `8/24` (tanpa kasus `meningkat` yang terjawab) dan `H2_t07` `10/24`.
2. **Kelas `stabil` bersifat sintetis**: `5` kasus `stabil` (`SYN_STAB_1`–`SYN_STAB_5`) dibuat artifisial karena data uji `split_v2` tidak memiliki pasangan `stabil`.
3. **Evaluasi isi kualitas bahasa (`H1_t03`)**: satu keluaran lolos v3 (`H1_t03 P10T_1->P10T_5`) menulis `"terdeteksi mengecil sebanyak 11,69%"` (diksi `"sebanyak"` di depan persen) dan satu keluaran `H1_t03` lain ditolak karena disclaimer klinisi tidak menyebut kata `"foto"`.
