# Perbedaan Prompt v1 vs Prompt v2 (`SK-4c`, Bahan Tabel 3.4 Bab 3)

- **`PROMPT_V1`**: identik byte-per-byte dengan `SYSTEM_PROMPT_TABEL_3_4` (`SHA-256`: `1bd66c4cb02cd1b9567c239d9d7e15327a1c5eae25ffc155642e5a56d8d26017`). Tidak ada satu karakter pun yang diubah dari `PROMPT_V1`.
- **`PROMPT_V2`**: mempertahankan seluruh `PROMPT_V1` sebagai dasar, lalu **menambahkan hanya** klarifikasi eksplisit terhadap aturan validator yang belum/kurang eksplisit pada hasil audit (`sk4c_prompt_audit.md`) serta 1 contoh *few-shot* per status tren. Tidak ada aturan baru di luar daftar validator yang ditambahkan.

## Daftar Instruksi yang Ditambahkan pada Prompt v2

| No. | Butir Tambahan di Prompt v2 | Celah Validator yang Ditutup |
|:--|:--|:--|
| **7** | **Whitelist Angka & Token Indeks**: menegaskan bahwa hanya `T₁` dan `A₀` (atau `T1`/`A0`) yang diizinkan sebagai token indeks; melarang penulisan `T2`, `T3`, `"kunjungan ke-2"`, atau angka tambahan di luar `[A0, A_t, delta_A, PAC]`. | V6 (`angka_asing:<num>`) — regex `extract_numbers_from_text` hanya mengabaikan `\b(?:T[₁1]\|A[₀0])\b`. |
| **8** | **Satuan Terlarang Lengkap**: menambahkan larangan eksplisit `mm`, `mm²`, `meter`, `inci`, dan `inch` selain `cm`/`cm²` pada mode `%` (serta menegaskan aturan mode `cm²`). | V5 (`satuan_asing:mm`, `meter_atau_inci`, `cm`). |
| **9** | **Tanda PAC Klinisi tanpa Spasi**: menegaskan bahwa `PAC > 0` pada `clinician_notes` wajib ditulis menempel langsung dengan `+` TANPA spasi (contoh `+25,00%`), dan `PAC < 0` dengan `-` TANPA spasi (`-40,00%`), karena JSON masukan tidak memuat tanda `+`. | V8 (`pac_klinisi_tanpa_tanda_plus` / `_minus`) — terjadi 6× pada `K4` di SK-4b. |
| **10** | **Kata Kunci Arah Tren & Larangan Kata Berlawanan**: merinci daftar tepat kata kunci yang wajib ada dan kata arah lawan yang dilarang pada masing-masing `menurun`, `meningkat` (beserta kata kerja `konsultasi`/`periksakan`/`hubungi` di `patient_narrative`), dan `stabil` (`stabil` / `tidak berubah` / `tidak terdeteksi perubahan`). | V9 (`kata_kunci_stabil_hilang`, `kata_berlawanan_pada_*`) & V10 (`ajakan_konsultasi_hilang`). |
| **11** | **Disclaimer Lengkap di Kedua Narasi**: menegaskan kedua field (`clinician_notes` dan `patient_narrative`) masing-masing wajib mengandung kata `estimasi` dan `foto` serta tindak lanjut klinis (`pemeriksaan`/`perawat`/`dokter`/`bukan diagnosis medis`). | V4 (`disclaimer_hilang:clinician_notes`) — terjadi 2× pada SK-4b ketika model menyingkat disclaimer di `clinician_notes`. |
| **Few-shot** | **Tiga Contoh Keluaran JSON Valid (1 per status tren)**: memakai angka contoh di luar seluruh 19 pasangan data uji `split_v2` (`8,00→6,00`; `8,00→7,76`; `6,40→8,96`), dan seluruhnya terverifikasi lolos `validate_narrative_output` melalui unit test otomatis. | Mengurangi kesalahan format JSON, hilangnya tanda `+` PAC pada klinisi, serta kebocoran satuan `cm` pada mode `%`. |
