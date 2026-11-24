# Ringkasan Evaluasi SK-2 (`resnet34_pretrained × zero_one`, `split_v2`)

Model utama: `resnet34_pretrained_zero_one_seed2024` (`val_dice = 0.7899`). Reliabilitas: 3 seed (`42, 123, 2024`).
Logika luas relatif, PAC, dan klasifikasi tren diimpor langsung dari `backend/app/services/pac.py`.

## C3. SK-2a — Ringkasan Galat Luas (`27` Citra Uji)

### Seed Utama (`seed2024`)

| Kelompok Luas GT | n | Median RAE | Mean RAE | Bias Bertanda | Bias (pp) | MAE (pp) | Pearson r | p-value |
|:-----------------|--:|-----------:|---------:|--------------:|----------:|---------:|----------:|--------:|
| `Semua` | 27 | 0.2234 | 1.4006 | +1.3589 | +1.8849 | 2.3054 | 0.9632 | 8.95e-16 |
| `<2%` | 6 | 2.1790 | 4.7902 | +4.7276 | +1.2093 | 1.2810 | -0.0289 | 9.57e-01 |
| `2-20%` | 18 | 0.2228 | 0.4912 | +0.4495 | +2.1169 | 2.7237 | 0.8986 | 4.07e-07 |
| `>20%` | 3 | 0.0285 | 0.0774 | +0.0774 | +1.8443 | 1.8443 | 0.7157 | 4.92e-01 |

### Rata-rata ± SD Tiga Seed (`42, 123, 2024`)

| Kelompok Luas GT | n | Median RAE | Mean RAE | Bias Bertanda | Bias (pp) | MAE (pp) | Pearson r |
|:-----------------|--:|-----------:|---------:|--------------:|----------:|---------:|----------:|
| `Semua` | 27 | 0.2583 ± 0.1615 | 1.4981 ± 0.6492 | 1.4262 ± 0.7331 | 1.7322 ± 2.1072 | 2.5589 ± 1.0954 | 0.9563 ± 0.0078 |
| `<2%` | 6 | 1.6661 ± 0.9946 | 5.1617 ± 1.9465 | 5.0965 ± 2.0119 | 1.3183 ± 0.6068 | 1.3776 ± 0.5526 | 0.0299 ± 0.0516 |
| `2-20%` | 18 | 0.2326 ± 0.1265 | 0.5047 ± 0.3175 | 0.4305 ± 0.4080 | 1.9254 ± 2.3268 | 2.8541 ± 1.2364 | 0.8786 ± 0.0240 |
| `>20%` | 3 | 0.0944 ± 0.0591 | 0.1316 ± 0.0686 | 0.0592 ± 0.1594 | 1.4008 ± 3.8223 | 3.1501 ± 1.6337 | 0.8011 ± 0.1715 |

## D4 & D5. SK-2b — Ringkasan Galat PAC & Kecocokan Tren (`19` Pasangan Kunjungan)

### Ringkasan `seed2024` & Rata-rata ± SD Tiga Seed

| Kelompok Pasangan | Median \|ΔPAC\| (s2024) | Mean \|ΔPAC\| (s2024) | Cocok Tren (s2024) | Median \|ΔPAC\| (3-seed) | Mean \|ΔPAC\| (3-seed) | Cocok Tren (3-seed) |
|:------------------|------------------------:|----------------------:|-------------------:|-------------------------:|-----------------------:|--------------------:|
| `Semua (n=19)` | 10.52 pp | 47.57 pp | 16/19 (84.2%) | 16.33 ± 6.05 pp | 89.52 ± 51.87 pp | 15.00 ± 1.00/19 (78.9 ± 5.3%) |
| `A0_GT >= 1% (n=15)` | 10.25 pp | 12.45 pp | 13/15 (86.7%) | 10.84 ± 1.26 pp | 22.01 ± 14.86 pp | 11.33 ± 1.53/15 (75.6 ± 10.2%) |
| `A0_GT < 1% (n=4)` | 156.52 pp | 179.27 pp | 3/4 (75.0%) | 222.54 ± 58.72 pp | 342.69 ± 191.89 pp | 3.67 ± 0.58/4 (91.7 ± 14.4%) |

### Rincian Per Seed (Semua `19` Pasangan)

| Seed | Median \|ΔPAC\| | Mean \|ΔPAC\| | Kecocokan 3 Kelas |
|-----:|-----------------:|---------------:|------------------:|
| 42 | 22.60 pp | 147.52 pp | 15/19 (78.9%) |
| 123 | 15.88 pp | 73.48 pp | 14/19 (73.7%) |
| 2024 | 10.52 pp | 47.57 pp | 16/19 (84.2%) |

### Matriks Konfusi (`seed2024`, n=19)

| GT \ Pred | menurun | stabil | meningkat |
|:----------|---:|---:|---:|
| `menurun` | 10 | 0 | 0 |
| `stabil` | 1 | 0 | 1 |
| `meningkat` | 1 | 0 | 6 |

### Matriks Konfusi Agregat 3 Seed (57 Pasangan-Seed)

| GT \ Pred | menurun | stabil | meningkat |
|:----------|---:|---:|---:|
| `menurun` | 25 | 3 | 2 |
| `stabil` | 3 | 0 | 3 |
| `meningkat` | 1 | 0 | 20 |

### Pasangan dengan Status Tren Tidak Cocok (12 kejadian dari 57 evaluasi)

| Seed | Pasien | Kunjungan | A0_GT (%) | At_GT (%) | A0_AI (%) | At_AI (%) | PAC_GT (%) | PAC_AI (%) | Tren GT | Tren AI |
|-----:|:-------|:----------|----------:|----------:|----------:|----------:|-----------:|-----------:|:--------|:--------|
| 42 | `Patient_10` | `P10T_4` | 14.30 | 14.08 | 6.89 | 14.19 | +1.55 | -105.96 | `stabil` | `meningkat` |
| 42 | `Patient_10` | `P10T_5` | 14.30 | 10.26 | 6.89 | 9.82 | +28.28 | -42.53 | `menurun` | `meningkat` |
| 42 | `Patient_16` | `P16T_5` | 16.50 | 15.11 | 15.66 | 15.98 | +8.47 | -2.03 | `menurun` | `stabil` |
| 42 | `Patient_17` | `P17T_2` | 5.05 | 4.83 | 7.61 | 4.54 | +4.35 | +40.34 | `stabil` | `menurun` |
| 123 | `Patient_10` | `P10T_4` | 14.30 | 14.08 | 14.72 | 15.73 | +1.55 | -6.82 | `stabil` | `meningkat` |
| 123 | `Patient_16` | `P16T_3` | 16.50 | 14.41 | 19.92 | 19.02 | +12.71 | +4.50 | `menurun` | `stabil` |
| 123 | `Patient_16` | `P16T_5` | 16.50 | 15.11 | 19.92 | 21.67 | +8.47 | -8.78 | `menurun` | `meningkat` |
| 123 | `Patient_17` | `P17T_2` | 5.05 | 4.83 | 12.06 | 9.82 | +4.35 | +18.58 | `stabil` | `menurun` |
| 123 | `Patient_18` | `P18T_2` | 15.26 | 5.86 | 15.78 | 15.25 | +61.62 | +3.38 | `menurun` | `stabil` |
| 2024 | `Patient_10` | `P10T_4` | 14.30 | 14.08 | 12.38 | 14.45 | +1.55 | -16.72 | `stabil` | `meningkat` |
| 2024 | `Patient_17` | `P17T_2` | 5.05 | 4.83 | 10.47 | 6.31 | +4.35 | +39.74 | `stabil` | `menurun` |
| 2024 | `Patient_25` | `P25T_4` | 0.77 | 1.14 | 1.20 | 0.93 | -48.51 | +22.32 | `meningkat` | `menurun` |
