# Ringkasan Manifest Split v2 (`split_v2.json`)

- **Versi**: `v2` (`derived_from`: `split_v1 + P15,P18 ke test`, `seed`: `42`, `created`: `2026-11-22`)
- **Pasien dipindah ke test**: `Patient_15` (dari `val`, 2 citra), `Patient_18` (dari `train`, 2 citra)
- **Pasangan kunjungan uji**: `19` pasangan (`27 - 8`), dengan `3` pasangan yang T1-nya berpenggaris (`Patient_15, Patient_17, Patient_18`)

## 1. Perbandingan Jumlah Pasien & Citra (`split_v1` vs `split_v2`)

| Subset | Pasien v1 | Citra v1 | Pasien v2 | Citra v2 | Perubahan |
|:-------|----------:|---------:|----------:|---------:|:----------|
| `train` | 27 | 98 | 26 | 96 | -Patient_18 (-2 citra) |
| `val` | 6 | 20 | 5 | 18 | -Patient_15 (-2 citra) |
| `test` | 6 | 23 | 8 | 27 | +Patient_15, +Patient_18 (+4 citra) |
| **Total** | **39** | **141** | **39** | **141** | **0 bocor / 0 hilang** |

## 2. Statistik Rasio Luas Luka per Subset (Mask `256x256` Inventaris)

| Subset | Min (%) | Median (%) | Mean (%) | Max (%) | Citra < 2% | Citra > 20% |
|:-------|--------:|-----------:|---------:|--------:|-----------:|------------:|
| `train` | 0.21 | 8.44 | 12.09 | 41.51 | 7 | 16 |
| `val` | 3.10 | 15.77 | 16.94 | 36.99 | 0 | 5 |
| `test` | 0.13 | 7.47 | 9.41 | 27.12 | 6 | 3 |

## 3. Daftar Pasien per Subset (`split_v2`)

- **`train` (26 pasien, 96 citra)**: Patient_2, Patient_3, Patient_4, Patient_5, Patient_6, Patient_7, Patient_9, Patient_11, Patient_12, Patient_13, Patient_19, Patient_20, Patient_24, Patient_27, Patient_28, Patient_29, Patient_30, Patient_31, Patient_32, Patient_33, Patient_34, Patient_35, Patient_36, Patient_37, Patient_38, Patient_39
- **`val` (5 pasien, 18 citra)**: Patient_1, Patient_8, Patient_14, Patient_21, Patient_26
- **`test` (8 pasien, 27 citra)**: Patient_10, Patient_15, Patient_16, Patient_17, Patient_18, Patient_22, Patient_23, Patient_25

## 4. Peringatan Cakupan Ukuran Luka

- Subset `val` tidak memiliki citra luka kecil (<2%); minimum=3.10%.
