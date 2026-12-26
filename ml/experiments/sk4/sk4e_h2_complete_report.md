# Laporan Pelengkapan SK-4e (`H2_t03`) & Banding Provider untuk Verifikasi

## 1. Identitas Eksperimen & Hash Terkunci
- **Model produksi**: `gemini-3.5-flash-lite` (API Google Generative Language resmi, tanpa `thinkingConfig`, `T = 0,3`, `maxOutputTokens = 800`, `timeout = 10 dtk`, `0` retry, jeda `1 dtk`).
- **Hash prompt terkunci (tidak berubah di seluruh `attempt=1`, `attempt=2`, `5` stabil baru, dan banding provider)**:
  - `prompt_sha256` (`PROMPT_H2`): `f2ef28057d3a8a986858e157c4d56af434bde5b2f72689c2c020a2511d05d177`
  - `fewshot_sha256` (`H2_EXAMPLES`): `9c0b76dd8aa3b9612607a5c5cac643fa571af65aba39c1fcc2bea10b53c0c1bb`
- **Validator**: Validator v3 (`re.IGNORECASE` aktif) tanpa perubahan aturan, validator lama tetap dicatat khusus kasus real (`sintetis=False`).
- **Berkas `attempt=1` tidak ditimpa**: `sk4e_gemini_results.csv` (`attempt=1`, 72 baris) tetap utuh; pelengkapan tersimpan terpisah di `sk4e_h2_complete_results.csv` (`15` baris).

---

## 2. Audit Distribusi 40 Kasus Gagal pada `attempt=1` (Pemeriksaan Bias Timeout)
Dari `72` panggilan `attempt=1` (malam hari ~23.35–23.40 WIB), `32` dijawab model dan `40` gagal transpor (`29` `http_503` + `11` `timeout_10s`, `0` `http_429`):

- **Per kondisi**:
  - `H2_t03`: `10` gagal (`5` `http_503`, `5` `timeout_10s`)
  - `H1_t03`: `16` gagal (`13` `http_503`, `3` `timeout_10s`)
  - `H2_t07`: `14` gagal (`11` `http_503`, `3` `timeout_10s`)
- **Per status tren**:
  - `menurun`: `17/36` gagal (`12` `503`, `5` `timeout`)
  - `meningkat`: `13/21` gagal (`11` `503`, `2` `timeout`)
  - `stabil` *(sintetis)*: `10/15` gagal (`6` `503`, `4` `timeout`)
- **Per pasien**: tersebar di seluruh `8` pasien real (`Patient_10`: 7, `Patient_25`: 6, `Patient_16`: 6, `Patient_23`: 5, `Patient_22`: 2, `Patient_17`: 2, `Patient_15`: 1, `Patient_18`: 1) dan `5` sintetis (`Synth_S5`: 3, `S4/S3/S2`: 2, `S1`: 1) — tidak menumpuk di satu pasien.
- **Per blok urutan (12 panggilan per blok)**:
  - Panggilan `1–12` (`H2_t03`): `8` ok, `3` `503`, `1` `timeout`
  - Panggilan `13–24` (`H2_t03`): `6` ok, `2` `503`, `4` `timeout`
  - Panggilan `25–36` (`H1_t03`): `4` ok, `5` `503`, `3` `timeout`
  - Panggilan `37–48` (`H1_t03`): `3` ok, `1` `validator`, `8` `503`
  - Panggilan `49–60` (`H2_t07`): `5` ok, `6` `503`, `1` `timeout`
  - Panggilan `61–72` (`H2_t07`): `5` ok, `5` `503`, `2` `timeout`
- **Panjang keluaran (token) & cek bias timeout**:
  - Pada `32` kasus yang berhasil dijawab: `token_keluar` mean `137,5`, median `134,0`, rentang `123–183`.
  - Korelasi Pearson antara `token_keluar` dan `latensi_ms` pada kasus yang terjawab sangat lemah (**$r = 0{,}141$**).
  - Pada `40` kasus gagal (`http_503` / `timeout_10s`), `usageMetadata` tidak dikembalikan oleh server (`token_keluar` kosong). Tidak ditemukan indikasi bahwa `timeout_10s` menyaring keluaran panjang secara sistematis.

---

## 3. Hasil `H2_t03`: `attempt=1`, `attempt=2 + 5 Stabil Baru`, dan Gabungan

Lima kasus `stabil` sintetis baru (`SYN_STAB_6` s.d. `SYN_STAB_10`) seluruhnya berada dalam $-5{,}0\% \le \text{PAC} \le +5{,}0\%$ dan $-1{,}0 \le \Delta A \le +1{,}0$ pp, dengan variasi $A_0$ dari `1,80%` (`< 2%`) hingga `24,00%`:
- `SYN_STAB_6`: $A_0=4{,}80\% \to A_t=4{,}95\%$ ($\Delta A=+0{,}15$, $\text{PAC}=-3{,}13\%$)
- `SYN_STAB_7`: $A_0=12{,}00\% \to A_t=11{,}64\%$ ($\Delta A=-0{,}36$, $\text{PAC}=+3{,}00\%$)
- `SYN_STAB_8`: $A_0=24{,}00\% \to A_t=23{,}28\%$ ($\Delta A=-0{,}72$, $\text{PAC}=+3{,}00\%$)
- `SYN_STAB_9`: $A_0=8{,}50\% \to A_t=8{,}84\%$ ($\Delta A=+0{,}34$, $\text{PAC}=-4{,}00\%$)
- `SYN_STAB_10` *(<2%)*: $A_0=1{,}80\% \to A_t=1{,}75\%$ ($\Delta A=-0{,}05$, $\text{PAC}=+2{,}78\%$)

| Subset `H2_t03` | Target | Dijawab | `lolos_lama` *(real saja)* | `lolos_v3` | Gagal Transpor | Error Angka | Latensi ms (mean / median / maks) |
|---|---:|---:|---:|---:|---|---:|---|
| **`attempt=1` — Real** | 19 | 13 | 13/13 (100%) | **13/13 (100%)** | 2 `503`, 4 `timeout` | **0** | 2101,98 / 1747,22 / 5861,96 |
| **`attempt=1` — Sintetis `stabil`** | 5 | 1 | — | **1/1 (100%)** | 3 `503`, 1 `timeout` | **0** | 2328,74 / 2328,74 / 2328,74 |
| **`attempt=2` — 10 Kasus Hilang** (`6` real + `4` sin) | 10 | 8 | 4/4 (100%) | **8/8 (100%)** | 2 `503` (`P10T_3`, `P25T_4`) | **0** | 4422,06 / 4569,11 / 5737,71 |
| **5 Kasus `stabil` Sintetis Baru** (`a=1`) | 5 | 5 | — | **5/5 (100%)** | 0 | **0** | 5061,72 / 4928,39 / 5801,64 |
| **GABUNGAN — Real** | 19 | **17** | **17/17 (100%)** | **17/17 (100%)** | 2 `503` tersisa | **0** | 2495,56 / 1800,95 / 5861,96 |
| **GABUNGAN — Sintetis `stabil`** | **10** | **10** | — | **10/10 (100%)** | **0** | **0** | 4791,84 / 4928,85 / 5801,64 |
| **GABUNGAN TOTAL `H2_t03`** | **29** | **27** | **17/17 (100%)** | **27/27 (100%)** | 2 `503` | **0** | 3346,03 / 2630,24 / 5861,96 |

---

## 4. Variasi Bahasa Gabungan `H2_t03` vs SK-4c `v2` (`_norm_for_sim` Identik)

| Kelompok | $n$ | Kemiripan vs Contoh (`clinician` / `patient`) | Antarnarasi Status Sama (`clinician` / `patient`) | Pembuka 5 Kata Unik Pasien |
|---|---:|---|---|---|
| **SK-4c `v2` (`3.5-flash-lite`)** | 16 *(real)* | `99,58%` / `99,72%` | `menurun`: `98,97% / 98,99%`<br>`meningkat`: `99,64% / 100,00%` | **2 / 16** *(9 + 7)* |
| **`H2_t03` Gabungan Total** | 27 | **`70,25%` / `71,43%`** *(Jaccard `45,38%` / `42,83%`)* | `menurun`: **`58,23% / 60,44%`** (`55` pasang)<br>`meningkat`: **`61,50% / 37,09%`** (`15` pasang)<br>`stabil` *(sintetis)*: **`64,97% / 50,61%`** (`45` pasang) | **16 / 27** *(maks 5/27)* |
| **`H2_t03` Gabungan Real** | 17 | `70,69%` / `77,67%` | seperti `menurun` & `meningkat` di atas | **11 / 17** *(maks 4/17)* |
| **`H2_t03` Gabungan `stabil` Sintetis** | 10 | `69,51%` / `60,83%` | **`64,97% / 50,61%`** (`45` pasang) | **7 / 10** *(maks 3/10)* |

---

## 5. Ringkasan Tambahan dalam Paket ZIP
1. **Banding Provider 6×2** (`sk4e_provider_compare.csv` & `sk4e_provider_compare.md`, commit `0e9a587`): Provider A (Google resmi `gemini-3.5-flash-lite`) dijawab `6/6` (`100%` lolos v3, `0` error angka), sedangkan Provider B (Gateway Wize — *via gateway pihak ketiga, identitas model tidak terverifikasi*, diminta `wz/deepseek-v4-flash` karena `gemini-3.5-flash-lite` tidak ada di `/v1/models`) gagal `6/6` (`http_502 wz_upstream_busy`), satu putaran tanpa retry.
2. **Telaah Manual**:
   - `sk4e_manual_review_filled.csv`: `44/44` baris dari `attempt=1` sudah ditelaah (`H2_t03`: `26/28` `tidak_ada`, `2/28` `minor`, `0` `sedang`/`mayor`; `H1_t03`: `7/7` klinisi `sedang` karena omisi arah & label PAC).
   - `sk4e_manual_review_tambahan.csv`: `26` baris baru (`13` kasus `H2_t03` dari `attempt=2` + `5` `stabil` baru × 2 narasi) siap untuk ditelaah manual.
