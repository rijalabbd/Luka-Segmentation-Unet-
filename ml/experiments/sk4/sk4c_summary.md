# Ringkasan SK-4c: Evaluasi Lengkap Iterasi Prompt v2 pada 19 Pasangan `split_v2`

## 1. Waktu, Model, & Konfigurasi Pengujian
- **Sesi 1 (Pasangan 1–7 A/B + Pasangan 8 A `attempt=1` `429`)**: **25 November 2026**, pukul **`04:33:00Z – 04:33:18Z`** UTC (**`11:33:00 – 11:33:18 WIB`**)
- **Sesi 2 (Lanjutan dengan jeda minimal 6,5 dtk antarpanggilan: Pasangan 8 `attempt=2` s.d. 19 A/B + Kondisi C)**: **25 November 2026**, pukul **`04:38:21Z – 04:45:46Z`** UTC (**`11:38:21 – 11:45:46 WIB`**)
- **Branch**: `ml-sk4c` (komit lanjutan di atas `16c58ef`)
- **Konfigurasi Tetap (Tidak Diubah)**: `temperature = 0,3`, `max_output_tokens = 800`, `gemini_timeout_seconds = 10,0 dtk`, **`0` retry internal**, validator (`FORBIDDEN_WORDS`, `V1`–`V10`), `PROMPT_V1`, dan `PROMPT_V2` tidak diubah.
- **Default `GEMINI_PROMPT_VERSION` di Kode**: tetap **`v1`**.
- **Verifikasi `pytest`**: **`80 passed, 2 skipped, 0 failed`** (`82` terkumpul; [`pytest_sk4c.txt`](pytest_sk4c.txt)), tanpa perubahan kode produksi pada sesi lanjutan ini.
- **Data Masukan**: 19 pasangan kunjungan longitudinal uji `split_v2` (mode persentase `%`) dari masker prediksi *checkpoint* `best_resnet34_unet_split_v2_seed2024.pth` ([`sk4c_eval_inputs.csv`](sk4c_eval_inputs.csv)): `12` pasangan `menurun`, `7` pasangan `meningkat`, `0` pasangan `stabil`; `4` pasangan dengan $A_0 < 2\%$ dan `15` pasangan dengan $A_0 \ge 2\%$.
- **Kejadian `http_429` & Gangguan Jaringan**:
  - Kondisi A pada pasangan ke-8 (`P16T_1->P16T_3`) `attempt=1` terkena `http_429` pada sesi 1, lalu dieksekusi ulang pada `attempt=2` di sesi 2 (keduanya tercatat di [`sk4c_eval_results.csv`](sk4c_eval_results.csv)).
  - Pada pasien `Patient_23` (panggilan 29–33, `04:40Z`), terjadi gangguan koneksi sesaat sehingga 1 panggilan A & 1 panggilan B terkena `timeout` dan 1 panggilan A & 2 panggilan B terkena `http_error:network` (`~42 ms`).
  - **Kondisi A dan Kondisi B selesai lengkap untuk seluruh 19 pasangan**. **Kondisi C (`gemini-3.5-flash + v2`)** sempat menjalankan 3 pasangan pertama (`P10T_1->P10T_2..T4`), lalu terkena `http_429` 3 kali berturut-turut pada `P10T_1->P10T_5` (setelah jeda 2× 90 detik) sehingga dihentikan oleh batas pengaman kuota (`quota_exhausted_http_429`).

---

## 2. Ringkasan Hasil per Kondisi (19 Pasangan)

| Kondisi | Model | Prompt | Pasangan Unik | Total Panggilan | `llm` | `http_503` | `timeout` | `http_429` | `http_error:network` | `validator_rejected` | Dijawab Model *(llm+val_rej)* | Lolos (`llm / dijawab`) | Lolos (`llm / total panggilan`) | Lolos (`llm / pasangan unik`) |
|:--|:--|:--:|:--:|:--:|:--:|:--:|:--:|:--:|:--:|:--:|:--:|:--:|:--:|:--:|
| **A** | `gemini-3.5-flash-lite` | `v1` | `19` | `20` | **1** | 0 | 1 | 1 *(a=1)* | 1 | 16 | `17` | **5,88%** (`1/17`) | **5,00%** (`1/20`) | **5,26%** (`1/19`) |
| **B** | `gemini-3.5-flash-lite` | `v2` | `19` | `19` | **16** | 0 | 1 | 0 | 2 | 0 | `16` | **100,00%** (`16/16`) | **84,21%** (`16/19`) | **84,21%** (`16/19`) |
| **C** | `gemini-3.5-flash` | `v2` | `4` *(dicoba)* | `6` | **2** | 0 | 1 | 3 | 0 | 0 | `2` | **100,00%** (`2/2`) | **33,33%** (`2/6`) | **50,00%** (`2/4`) |

---

## 3. Breakdown Menurut Status Tren & Kelompok Luas Awal (Hasil Akhir per Pasangan Unik)

### 3.1 Menurut Status Tren (`menurun` / `stabil` / `meningkat`)

| Status Tren | Total Pasangan `split_v2` | Kondisi A (`v1`): `llm` / ditolak / transpor | Kondisi B (`v2`): `llm` / ditolak / transpor | Kondisi C (`3.5-flash + v2`): `llm` / ditolak / transpor |
|:--|--:|:--|:--|:--|
| **`menurun`** | `12` | **1** / 9 / 2 *(1 timeout, 1 net)* | **9** / 0 / 3 *(1 timeout, 2 net)* | **0** / 0 / 1 *(1 `http_429` ×3)* |
| **`stabil`** | `0` | — | — | — |
| **`meningkat`** | `7` | **0** / 7 / 0 | **7** / 0 / 0 | **2** / 0 / 1 *(1 timeout)* |

### 3.2 Menurut Kelompok Luas Awal ($A_0 < 2\%$ vs $A_0 \ge 2\%$)

| Kelompok $A_0$ | Total Pasangan | Kondisi A (`v1`): `llm` / ditolak / transpor | Kondisi B (`v2`): `llm` / ditolak / transpor | Kondisi C (`3.5-flash + v2`): `llm` / ditolak / transpor |
|:--|--:|:--|:--|:--|
| **$A_0 < 2\%$** | `4` | **0** / 4 / 0 | **4** / 0 / 0 | *(tidak tercapai — 0 dicoba)* |
| **$A_0 \ge 2\%$** | `15` | **1** / 12 / 2 *(1 timeout, 1 net)* | **12** / 0 / 3 *(1 timeout, 2 net)* | **2** / 0 / 2 *(1 timeout, 1 `429`)* |

---

## 4. Breakdown Menurut Pasien (8 Pasien Uji)

| Pasien | $A_0$ (%) | Jumlah Pasangan | Kondisi A (`v1`): `llm` / ditolak / transpor | Kondisi B (`v2`): `llm` / ditolak / transpor | Kondisi C (`3.5-flash + v2`) |
|:--|:--|--:|:--|:--|:--|
| `Patient_10` | `12,40%` | `5` | 0 / 5 / 0 | **5** / 0 / 0 | 2 `llm`, 1 `timeout`, 1 `429` *(4 dicoba)* |
| `Patient_15` | `9,31%` | `1` | 0 / 1 / 0 | **1** / 0 / 0 | *(tidak dijalankan)* |
| `Patient_16` | `19,84%` | `4` | 0 / 4 / 0 *(a=1 P16T_3 `429`, a=2 ditolak)* | **4** / 0 / 0 | *(tidak dijalankan)* |
| `Patient_17` | `10,47%` | `1` | 0 / 1 / 0 | **1** / 0 / 0 | *(tidak dijalankan)* |
| `Patient_18` | `11,84%` | `1` | 0 / 1 / 0 | **1** / 0 / 0 | *(tidak dijalankan)* |
| `Patient_22` *(<2%)* | `1,59%` | `1` | 0 / 1 / 0 | **1** / 0 / 0 | *(tidak dijalankan)* |
| `Patient_23` | `22,77%` | `3` | **1** / 0 / 2 *(1 timeout, 1 net)* | 0 / 0 / 3 *(1 timeout, 2 net)* | *(tidak dijalankan)* |
| `Patient_25` *(<2%)* | `1,20%` | `3` | 0 / 3 / 0 | **3** / 0 / 0 | *(tidak dijalankan)* |

- **Pengamatan**: Pada Kondisi B, `3/19` kegagalan non-validator semuanya terkonsentrasi pada satu pasien (`Patient_23`) saat gangguan *timeout*/jaringan terjadi pada jendela `04:40Z`; seluruh `16` pasangan pada `7` pasien lain (`Patient_10, 15, 16, 17, 18, 22, 25`) lolos 100% pada Kondisi B. Pada Kondisi A, penolakan `v1` merata di `7` pasien (`16/17` panggilan yang dijawab model ditolak validator).

---

## 5. Frekuensi Alasan `validator_rejected` & Contoh Teks Ditolak

| Alasan Penolakan | Kondisi A (`v1`) | Kondisi B (`v2`) | Kondisi C (`3.5-flash + v2`) | Contoh Teks Ditolak (`teks_ditolak_klinisi` / `pasien` pada Kondisi A) |
|:--|--:|--:|--:|:--|
| `validator_rejected:arah_tren_atau_format_pac_tidak_sesuai:pac_klinisi_tanpa_tanda_plus` | **6** | 0 | 0 | `P10T_1->P10T_5` klinisi: `"...delta_A -1,45%, dan PAC -11,69%..."` (tanda `-` alih-alih `+` pada `PAC=+11,69`) |
| `validator_rejected:satuan_asing:cm` | **5** | 0 | 0 | `P15T_1->P15T_2` klinisi: `"...nilai A0 9,31 cm², A_t 3,74 cm², delta_A -5,57 cm², dan PAC -59,83%..."` |
| `validator_rejected:arah_tren_atau_format_pac_tidak_sesuai:kata_kunci_meningkat_hilang` | **4** | 0 | 0 | `P10T_1->P10T_2` pasien: `"...ukuran luka Anda berubah dengan luas awal 12,4% dan luas saat ini 27,89%..."` (tanpa `meningkat`/`membesar`/`bertambah`) |
| `validator_rejected:arah_tren_atau_format_pac_tidak_sesuai:kata_kunci_menurun_hilang` | **1** | 0 | 0 | `P17T_1->P17T_2` klinisi: `"...A0 = 10,47 %, A_t = 6,31 %, delta_A = -4,16 %, dan PAC = +39,73 %..."` (tanpa kata `menurun`/`mengecil`/`berkurang`) |
| **Total `validator_rejected`** | **16** | **0** | **0** | — |

---

## 6. Statistik Latensi Panggilan `llm` Saja

| Kondisi | Jumlah `llm` | Mean (ms) | Median (ms) | P95 (ms) | Min (ms) | Maks (ms) |
|:--|:--:|:--:|:--:|:--:|:--:|:--:|
| **A** (`3.5-flash-lite + v1`) | `1` | `1465,65` | `1465,65` | `1465,65` | `1465,65` | `1465,65` |
| **B** (`3.5-flash-lite + v2`) | `16` | `1404,74` | `1242,60` | `2166,26` | `1050,27` | `2610,06` |
| **C** (`3.5-flash + v2`) | `2` | `8380,02` | `8380,02` | `9048,78` | `7636,95` | `9123,09` |

---

## 7. Kemiripan Frasa Keluaran `llm` v2 terhadap Contoh *Few-Shot* `PROMPT_V2`

Untuk setiap narasi valid `llm` ber-prompt `v2`, seluruh token angka diganti `<NUM>` dan indeks tetap (`T₁`, `A₀`) diganti `<IDX>`, lalu dihitung rasio `SequenceMatcher`, Jaccard 3-gram kata, serta kecocokan struktur non-angka 100% terhadap contoh *few-shot* bertren sama di `PROMPT_V2`:

| Kondisi & Field | `n` | Struktur 100% Identik | `SequenceMatcher` Mean (Min–Maks) | Jaccard 3-gram Mean (Min–Maks) |
|:--|--:|--:|:--:|:--:|
| **B (`3.5-flash-lite`)** — `clinician_notes` | `16` | **12 / 16** | **99,58%** (`98,16%–100,00%`) | **93,42%** (`69,05%–100,00%`) |
| **B (`3.5-flash-lite`)** — `patient_narrative` | `16` | **14 / 16** | **99,71%** (`97,31%–100,00%`) | **98,30%** (`86,36%–100,00%`) |
| **C (`3.5-flash`)** — `clinician_notes` | `2` | **2 / 2** | **100,00%** (`100,00%–100,00%`) | **100,00%** (`100,00%–100,00%`) |
| **C (`3.5-flash`)** — `patient_narrative` | `2` | **0 / 2** | **34,17%** (`32,81%–35,54%`) | **35,01%** (`34,43%–35,59%`) |

*(Dicatat secara objektif tanpa menyimpulkan kualitas teks: `gemini-3.5-flash-lite` pada Kondisi B menyalin hampir persis templat kalimat dari contoh few-shot sambil mengisi angka/tanda baru, sedangkan pada Kondisi C `gemini-3.5-flash` mempertahankan struktur contoh di `clinician_notes` tetapi menyusun kalimat baru pada `patient_narrative`.)*

---

## 8. Keterbatasan
1. **Kondisi C hanya menjangkau 4 pasangan (2 `llm`, 1 `timeout`, 3 `http_429`)**: Kuota `http_429` tercapai setelah `3` kali backoff 90 detik pada `P10T_1->P10T_5`.
2. **Hanya mode persentase (`%`) dan 0 pasangan `stabil`**: Sesuai prediksi `seed2024`, tidak ada pasangan uji berstatus `stabil`; mode kalibrasi `cm²` tidak dievaluasi pada SK-4c.
3. **Telaah manual kosong**: Kolom `fabrikasi`, `negasi`, `kausalitas`, `omisi`, `catatan` pada `ml/experiments/sk4/sk4c_eval_results.csv` dikosongkan untuk telaah manual pengguna.
