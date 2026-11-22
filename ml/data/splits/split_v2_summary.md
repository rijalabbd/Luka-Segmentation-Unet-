# Ringkasan Manifest Split v2 (`split_v2.json` — Revisi Validasi)

- **Versi**: `v2` (`derived_from`: `split_v1 + P15,P18 ke test; P7 ke val`, `seed`: `42`, `created`: `2026-11-22`)
- **Perpindahan pasien**:
  - `Patient_15`: `val` → `test` (`2` citra: `P15T_1`, `P15T_2` — penggaris penuh)
  - `Patient_18`: `train` → `test` (`2` citra: `P18T_1`, `P18T_2` — penggaris penuh)
  - `Patient_7`: `train` → `val` (`2` citra: `P7T_1` `0.73%`, `P7T_2` `2.42%` — mengembalikan ukuran val menjadi `6` pasien / `20` citra dan memberi cakupan luka kecil `< 2%` di `val`)
- **Pasangan kunjungan uji**: `19` pasangan (`27 - 8`), dengan `3` pasangan yang T1-nya berpenggaris (`Patient_15, Patient_17, Patient_18`)

## 1. Perbandingan Jumlah Pasien & Citra (`split_v1` vs `split_v2` revisi)

| Subset | Pasien v1 | Citra v1 | Pasien v2 | Citra v2 | Perubahan |
|:-------|----------:|---------:|----------:|---------:|:----------|
| `train` | 27 | 98 | 25 | 94 | -Patient_18, -Patient_7 (-4 citra) |
| `val` | 6 | 20 | 6 | 20 | -Patient_15, +Patient_7 (net 0) |
| `test` | 6 | 23 | 8 | 27 | +Patient_15, +Patient_18 (+4 citra) |
| **Total** | **39** | **141** | **39** | **141** | **0 bocor / 0 hilang** |

## 2. Statistik Rasio Luas Luka per Subset (Mask `256x256` Inventaris)

| Subset | Min (%) | Median (%) | Mean (%) | Max (%) | Citra < 2% | Citra > 20% |
|:-------|--------:|-----------:|---------:|--------:|-----------:|------------:|
| `train` | 0.21 | 8.60 | 12.31 | 41.51 | 6 | 16 |
| `val` | 0.73 | 14.97 | 15.40 | 36.99 | 1 | 5 |
| `test` | 0.13 | 7.47 | 9.41 | 27.12 | 6 | 3 |

## 3. Daftar Pasien per Subset (`split_v2` revisi)

- **`train` (25 pasien, 94 citra)**: Patient_2, Patient_3, Patient_4, Patient_5, Patient_6, Patient_9, Patient_11, Patient_12, Patient_13, Patient_19, Patient_20, Patient_24, Patient_27, Patient_28, Patient_29, Patient_30, Patient_31, Patient_32, Patient_33, Patient_34, Patient_35, Patient_36, Patient_37, Patient_38, Patient_39
- **`val` (6 pasien, 20 citra)**: Patient_1, Patient_7, Patient_8, Patient_14, Patient_21, Patient_26
- **`test` (8 pasien, 27 citra)**: Patient_10, Patient_15, Patient_16, Patient_17, Patient_18, Patient_22, Patient_23, Patient_25

## 4. Cakupan Ukuran Luka

- Semua subset (`train`, `val`, `test`) memiliki minimal 1 citra luka kecil (`< 2%`) dan luka besar (`> 20%`).
