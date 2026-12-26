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

---

## SK-2c — Sensitivitas Skala Foto (`k ∈ {0.7..1.3}`)

- Metode transformasi: affine skala terpusat centroid masker GT pada resolusi asli (`cv2.INTER_LINEAR` + `cv2.BORDER_REFLECT_101` untuk citra saat `k < 1` dan `k != 1`; `cv2.INTER_NEAREST` + nol padding untuk masker), lalu `resize 256×256`, `x/255.0`, threshold `>= 0.5`.
- Figur overlay kualitatif (`seed2024`, 16 citra): 14 citra wajib + 2 Dice tertinggi (P10T_2, P10T_3) disimpan di `ml/experiments/sk2/figures/`.
- Citra dengan masker GT terpotong tepi pada `k > 1` (dikeluarkan dari statistik utama): `k=1.1`: n=4 (P17T_2, P18T_1, P18T_2, P25T_4); `k=1.2`: n=7 (P16T_1, P16T_5, P17T_2, P18T_1, P18T_2, P23T_1, P25T_4); `k=1.3`: n=8 (P10T_4, P16T_1, P16T_5, P17T_2, P18T_1, P18T_2, P23T_1, P25T_4).

### Tabel C1 — Segmentasi per `k` (Luka Terpotong Dikeluarkan)

| k | n_valid (keluar) | Dice s2024 | Median RAE s2024 | Dice (3-seed) | Median RAE (3-seed) | Mean RAE (3-seed) |
|--:|:----------------:|-----------:|-----------------:|--------------:|--------------------:|------------------:|
| 0.7 | 27 (0) | 0.6004 | 0.7627 | 0.5997 ± 0.0209 | 0.6488 ± 0.2277 | 3.0079 ± 0.9229 |
| 0.8 | 27 (0) | 0.6257 | 0.4403 | 0.6341 ± 0.0415 | 0.4558 ± 0.2585 | 2.7844 ± 1.2159 |
| 0.9 | 27 (0) | 0.6503 | 0.3147 | 0.6559 ± 0.0385 | 0.3596 ± 0.2329 | 2.3372 ± 1.0485 |
| 1.0 | 27 (0) | 0.6842 | 0.2240 | 0.6882 ± 0.0380 | 0.2582 ± 0.1617 | 1.5001 ± 0.6497 |
| 1.1 | 23 (4) | 0.7028 | 0.2598 | 0.7028 ± 0.0376 | 0.2298 ± 0.0951 | 1.3563 ± 0.4224 |
| 1.2 | 20 (7) | 0.7187 | 0.2907 | 0.7200 ± 0.0307 | 0.3067 ± 0.1343 | 1.2550 ± 0.3797 |
| 1.3 | 19 (8) | 0.7334 | 0.2548 | 0.7185 ± 0.0326 | 0.2621 ± 0.0990 | 1.1093 ± 0.4102 |

### Tabel C2 — Efek Skala ke PAC (`T1` Tetap `k=1`, Hanya `T2..Tn` Diskala; Terpotong Dikeluarkan)

| k | n_pair (keluar) | Med \|ΔPAC vs GT(1)\| s2024 | Med \|ΔPAC vs semu_AI\| s2024 | Med \|ΔPAC vs semu_GT\| s2024 | Berubah Tren s2024 | Med \|ΔPAC vs GT(1)\| (3-seed) | Berubah Tren (3-seed) |
|--:|:---------------:|----------------------------:|-----------------------------:|-----------------------------:|-------------------:|-------------------------------:|----------------------:|
| 0.7 | 19 (0) | 38.66 pp | 9.04 pp | 10.43 pp | 3/19 | 30.82 ± 8.91 pp | 3.67 ± 1.15/19 |
| 0.8 | 19 (0) | 25.09 pp | 7.63 pp | 11.60 pp | 3/19 | 23.71 ± 2.15 pp | 3.00 ± 1.00/19 |
| 0.9 | 19 (0) | 11.24 pp | 2.52 pp | 12.93 pp | 2/19 | 14.90 ± 7.92 pp | 2.33 ± 1.53/19 |
| 1.0 | 19 (0) | 10.51 pp | 0.00 pp | 10.51 pp | 0/19 | 16.30 ± 6.03 pp | 0.00 ± 0.00/19 |
| 1.1 | 16 (3) | 17.31 pp | 3.05 pp | 11.48 pp | 4/16 | 22.01 ± 4.30 pp | 3.33 ± 0.58/16 |
| 1.2 | 15 (4) | 35.10 pp | 6.68 pp | 16.83 pp | 3/15 | 39.38 ± 3.79 pp | 2.67 ± 0.58/15 |
| 1.3 | 14 (5) | 40.18 pp | 9.59 pp | 21.42 pp | 4/14 | 52.53 ± 11.97 pp | 3.00 ± 1.00/14 |

### Tabel C3 — Subset `A0_GT >= 1%` pada SK-2c

| k | n_pair | Med \|ΔPAC vs GT(1)\| s2024 | Med \|ΔPAC vs semu_AI\| s2024 | Berubah Tren s2024 | Med \|ΔPAC vs GT(1)\| (3-seed) | Berubah Tren (3-seed) |
|--:|-------:|----------------------------:|-----------------------------:|-------------------:|-------------------------------:|----------------------:|
| 0.7 | 15 | 26.15 pp | 4.50 pp | 2/15 | 24.56 ± 3.40 pp | 3.33 ± 1.53/15 |
| 0.8 | 15 | 16.20 pp | 4.51 pp | 2/15 | 19.35 ± 2.74 pp | 2.67 ± 1.15/15 |
| 0.9 | 15 | 8.99 pp | 1.71 pp | 1/15 | 11.24 ± 4.69 pp | 2.00 ± 1.73/15 |
| 1.0 | 15 | 10.26 pp | 0.00 pp | 0/15 | 10.85 ± 1.28 pp | 0.00 ± 0.00/15 |
| 1.1 | 13 | 14.14 pp | 2.66 pp | 4/13 | 19.57 ± 5.23 pp | 3.33 ± 0.58/13 |
| 1.2 | 12 | 28.81 pp | 5.18 pp | 3/12 | 32.49 ± 3.62 pp | 2.67 ± 0.58/12 |
| 1.3 | 11 | 37.21 pp | 4.02 pp | 3/11 | 40.57 ± 3.66 pp | 2.67 ± 0.58/11 |

---

## SK-2d — Kalibrasi Penggaris & Perbandingan PAC Relatif vs `cm²` (`seed2024`, `n=3` Pasangan)

- Logika kalibrasi dan PAC longitudinal diimpor langsung dari `backend/app/services/calibration.py` (`compute_and_validate_calibration`) dan `backend/app/services/pac.py` (`calculate_relative_area`, `evaluate_visit_longitudinal`).
- Karena hanya `n=3` pasangan (`P15, P17, P18`), tidak dihitung *p-value*.

### Bagian A — Verifikasi Titik Penggaris (`sk2d_check_<citra>.png`)

| Citra | Resolusi (px) | Jarak (cm) | Δpx | px/cm | Figur Zoom |
|:------|:-------------:|-----------:|----:|------:|:-----------|
| `P15T_1` | 640×853 | 3 | 143.20 | 47.73 | `sk2d_check_P15T_1.png` |
| `P15T_2` | 480×640 | 3 | 106.65 | 35.55 | `sk2d_check_P15T_2.png` |
| `P17T_1` | 640×808 | 4 | 152.24 | 38.06 | `sk2d_check_P17T_1.png` |
| `P17T_2` | 640×853 | 2 | 140.02 | 70.01 | `sk2d_check_P17T_2.png` |
| `P18T_1` | 640×853 | 1 | 55.45 | 55.45 | `sk2d_check_P18T_1.png` |
| `P18T_2` | 640×853 | 1 | 57.88 | 57.88 | `sk2d_check_P18T_2.png` |

| Pasien | Res T1 → T2 | px/cm T1 | px/cm T2 | Rasio T2/T1 (Mentah) | Faktor Res (`√(W·H)`) | Rasio T2/T1 (Disesuaikan) | Rasio Adj (`diag`) | Status Rentang `0.87–1.15` |
|:-------|:------------:|---------:|---------:|---------------------:|----------------------:|--------------------------:|-------------------:|:---------------------------|
| `Patient_15` | 640x853 → 480x640 | 47.73 | 35.55 | 0.7448 | 0.7501 | 0.9929 | 0.9928 | Dalam rentang (mentah <0.87 krn resolusi 0.75×) |
| `Patient_17` | 640x808 → 640x853 | 38.06 | 70.01 | 1.8394 | 1.0275 | 1.7903 | 1.7780 | **DITANDAI (di luar rentang)** |
| `Patient_18` | 640x853 → 640x853 | 55.45 | 57.88 | 1.0437 | 1.0000 | 1.0437 | 1.0437 | Dalam rentang |

### Bagian B1 — Luas Per Citra (`%` dan `cm²`, GT vs AI `seed2024`)

| Citra | Dice | Luas GT (%) | Luas AI (%) | RAE (%) | Luas GT (cm²) | Luas AI (cm²) | RAE (cm²) |
|:------|-----:|------------:|------------:|--------:|--------------:|--------------:|----------:|
| `P15T_1` | 0.7268 | 5.75% | 9.31% | 0.6182 | 13.78 | 22.30 | 0.6183 |
| `P15T_2` | 0.7833 | 2.40% | 3.74% | 0.5533 | 5.85 | 9.08 | 0.5521 |
| `P17T_1` | 0.6390 | 5.05% | 10.47% | 1.0713 | 18.04 | 37.37 | 1.0715 |
| `P17T_2` | 0.7875 | 4.83% | 6.31% | 0.3049 | 5.38 | 7.03 | 0.3067 |
| `P18T_1` | 0.7900 | 15.26% | 11.84% | 0.2240 | 27.08 | 21.02 | 0.2238 |
| `P18T_2` | 0.4502 | 5.86% | 7.00% | 0.1957 | 9.54 | 11.41 | 0.1960 |

### Bagian B2 — Perbandingan PAC & Status Tren Per Pasangan (`T1` vs `T2`)

| Pasien | PAC Rel GT | PAC Rel AI | ΔPAC Rel | Tren Rel (GT / AI / Cocok) | PAC cm² GT | PAC cm² AI | ΔPAC cm² | Tren cm² (GT / AI / Cocok) |
|:-------|-----------:|-----------:|---------:|:--------------------------:|-----------:|-----------:|---------:|:--------------------------:|
| `Patient_15` | +58.19% | +59.86% | +1.67 pp | `menurun` / `menurun` / Ya | +57.55% | +59.28% | +1.73 pp | `menurun` / `menurun` / Ya |
| `Patient_17` | +4.35% | +39.74% | +35.39 pp | `stabil` / `menurun` / Tidak | +70.18% | +81.19% | +11.01 pp | `menurun` / `menurun` / Ya |
| `Patient_18` | +61.62% | +40.86% | -20.76 pp | `menurun` / `menurun` / Ya | +64.77% | +45.72% | -19.05 pp | `menurun` / `menurun` / Ya |

### Bagian B3 — Simulasi Perubahan Jarak Kamera Hanya pada `T2` (`k ∈ {0.8, 0.9, 1.1, 1.2}`)

| k | Pasien | Δpx_k / Δpx_1 | Dikeluarkan (Alasan) | PAC Rel AI (Δ vs k=1) | Tren Rel | PAC cm² AI (Δ vs k=1) | Tren cm² |
|--:|:-------|--------------:|:---------------------|----------------------:|:--------:|----------------------:|:--------:|
| 0.8 | `Patient_15` | 0.8000 | Tidak | +64.70% (+4.84 pp) | `menurun` | +44.04% (-15.24 pp) | `menurun` |
| 0.8 | `Patient_17` | 0.8000 | Tidak | +49.46% (+9.72 pp) | `menurun` | +75.35% (-5.84 pp) | `menurun` |
| 0.8 | `Patient_18` | 0.8000 | Tidak | +54.47% (+13.61 pp) | `menurun` | +34.68% (-11.04 pp) | `menurun` |
| 0.9 | `Patient_15` | 0.9000 | Tidak | +62.55% (+2.69 pp) | `menurun` | +53.09% (-6.19 pp) | `menurun` |
| 0.9 | `Patient_17` | 0.9000 | Tidak | +37.54% (-2.20 pp) | `menurun` | +75.94% (-5.25 pp) | `menurun` |
| 0.9 | `Patient_18` | 0.9000 | Tidak | +50.38% (+9.52 pp) | `menurun` | +43.77% (-1.95 pp) | `menurun` |
| 1.1 | `Patient_15` | 1.1000 | **Ya** (`ruler_out_of_bounds`) | +52.57% (-7.29 pp) | `menurun` | N/A (kalibrasi ditolak) | N/A |
| 1.1 | `Patient_17` | 1.1000 | **Ya** (`gt_clipped`) | +32.29% (-7.45 pp) | `menurun` | +82.55% (+1.36 pp) | `menurun` |
| 1.1 | `Patient_18` | 1.1000 | **Ya** (`gt_clipped;ruler_out_of_bounds`) | +38.12% (-2.74 pp) | `menurun` | N/A (kalibrasi ditolak) | N/A |
| 1.2 | `Patient_15` | 1.2000 | **Ya** (`ruler_out_of_bounds`) | +48.88% (-10.98 pp) | `menurun` | N/A (kalibrasi ditolak) | N/A |
| 1.2 | `Patient_17` | 1.2000 | **Ya** (`gt_clipped;ruler_out_of_bounds`) | +27.06% (-12.68 pp) | `menurun` | N/A (kalibrasi ditolak) | N/A |
| 1.2 | `Patient_18` | 1.2000 | **Ya** (`gt_clipped;ruler_out_of_bounds`) | +25.24% (-15.62 pp) | `menurun` | N/A (kalibrasi ditolak) | N/A |

### Bagian B4 — Sensitivitas Klik Penggaris (Jitter Gaussian `1000` Draw, Masker AI Tetap)

| σ (px) | Pasien | Ditolak Backend (T1 / T2 / Pair) | Luas T1 cm² Median (2.5–97.5%) | Luas T2 cm² Median (2.5–97.5%) | PAC cm² Median (2.5–97.5%) | Tren Berubah |
|-------:|:-------|:--------------------------------:|-------------------------------:|-------------------------------:|---------------------------:|-------------:|
| 1.0 | `Patient_15` | 0 / 0 / 0 | 22.29 (21.47–23.18) | 9.06 (8.65–9.55) | +59.33% (+56.78–+61.75%) | 0/1000 |
| 1.0 | `Patient_17` | 0 / 0 / 0 | 37.35 (36.03–38.62) | 7.03 (6.76–7.29) | +81.17% (+80.12–+82.20%) | 0/1000 |
| 1.0 | `Patient_18` | 0 / 0 / 0 | 20.98 (19.12–23.17) | 11.42 (10.50–12.55) | +45.45% (+37.99–+52.44%) | 0/1000 |
| 2.0 | `Patient_15` | 0 / 0 / 0 | 22.30 (20.76–24.14) | 9.09 (8.20–10.15) | +59.25% (+53.64–+64.14%) | 0/1000 |
| 2.0 | `Patient_17` | 0 / 0 / 0 | 37.29 (34.67–40.16) | 7.00 (6.47–7.65) | +81.25% (+79.01–+83.23%) | 0/1000 |
| 2.0 | `Patient_18` | 0 / 0 / 0 | 21.06 (17.37–25.89) | 11.29 (9.43–14.03) | +46.47% (+28.59–+59.40%) | 0/1000 |

---

## Cek Tambahan SK-2c

### C1 — Subset Citra Non-Terpotong di Semua `k` (`n=19`, Dikeluarkan `n=8`: P10T_4, P16T_1, P16T_5, P17T_2, P18T_1, P18T_2, P23T_1, P25T_4)

| k | n_subset | Dice s2024 | Median RAE s2024 | Mean RAE s2024 | Dice (3-seed) | Median RAE (3-seed) | Mean RAE (3-seed) |
|--:|---------:|-----------:|-----------------:|---------------:|--------------:|--------------------:|------------------:|
| 0.7 | 19 | 0.6182 | 0.8305 | 4.2729 | 0.6225 ± 0.0297 | 0.6460 ± 0.2910 | 3.7262 ± 1.1110 |
| 0.8 | 19 | 0.6282 | 0.7341 | 4.6997 | 0.6476 ± 0.0545 | 0.5631 ± 0.2854 | 3.6110 ± 1.6143 |
| 0.9 | 19 | 0.6514 | 0.7074 | 3.7471 | 0.6639 ± 0.0488 | 0.6036 ± 0.1964 | 3.0814 ± 1.3543 |
| 1.0 | 19 | 0.6755 | 0.5533 | 1.9110 | 0.6900 ± 0.0500 | 0.4674 ± 0.2301 | 1.9970 ± 0.8087 |
| 1.1 | 19 | 0.7017 | 0.5090 | 1.5940 | 0.7029 ± 0.0454 | 0.4160 ± 0.2404 | 1.6143 ± 0.4992 |
| 1.2 | 19 | 0.7094 | 0.3218 | 1.2347 | 0.7106 ± 0.0333 | 0.3384 ± 0.1637 | 1.3156 ± 0.3988 |
| 1.3 | 19 | 0.7334 | 0.2548 | 0.8804 | 0.7185 ± 0.0326 | 0.2621 ± 0.0990 | 1.1093 ± 0.4102 |

### C2 — Piksel Prediksi pada Area Padding saat `k < 1` (`27` Citra)

| k | Seed / Ringkasan | Citra dgn FP Pad | Pad / Total Pred (%) | Mean Prop/Citra (%) | Dice (Sebelum → Sesudah Buang Pad) | Median RAE (Sebelum → Sesudah) |
|--:|:-----------------|:---------------:|---------------------:|--------------------:|:------------------------------------|:-------------------------------|
| 0.7 | `seed2024` | 13/27 | 10.76% (13591/126298) | 9.57% | 0.6004 → 0.6296 (+0.0293) | 0.7627 → 0.5743 |
| 0.7 | `3-seed` | 14.33 ± 1.53/27 | 9.68 ± 0.99% | 7.55 ± 1.97% | 0.5997 ± 0.0209 → 0.6223 ± 0.0194 | 0.6488 ± 0.2277 → 0.5223 ± 0.1601 |
| 0.8 | `seed2024` | 12/27 | 3.12% (4553/146145) | 5.24% | 0.6257 → 0.6382 (+0.0125) | 0.4403 → 0.4403 |
| 0.8 | `3-seed` | 11.33 ± 3.06/27 | 3.06 ± 0.83% | 4.01 ± 1.45% | 0.6341 ± 0.0415 → 0.6448 ± 0.0391 | 0.4558 ± 0.2585 → 0.4652 ± 0.2450 |
| 0.9 | `seed2024` | 11/27 | 1.28% (2188/171195) | 2.81% | 0.6503 → 0.6572 (+0.0070) | 0.3147 → 0.3133 |
| 0.9 | `3-seed` | 10.00 ± 2.65/27 | 1.07 ± 0.46% | 2.03 ± 0.88% | 0.6559 ± 0.0385 → 0.6616 ± 0.0381 | 0.3596 ± 0.2329 → 0.3407 ± 0.2294 |
- Top FP padding `seed2024` pada `k=0.7`: P23T_1 (3614 px / 34.9%), P16T_5 (2385 px / 20.4%), P25T_2 (1837 px / 41.1%).
- Top FP padding `seed2024` pada `k=0.8`: P22T_2 (902 px / 25.9%), P25T_2 (840 px / 18.4%), P25T_4 (512 px / 25.4%).
- Top FP padding `seed2024` pada `k=0.9`: P22T_2 (828 px / 23.0%), P25T_4 (381 px / 25.9%), P16T_2 (216 px / 2.1%).

### C3 — Audit Ambang ±5% & Baseline `<1%` pada Pasangan Berubah Tren (`k=0.9` dan `k=1.1`)

- **seed2024, `k=0.9`** (`n=2`): `PAC_GT(1)` dalam ±5 pp batas = 1/2, `A0_GT < 1%` = 1/2, salah satu/keduanya = **2/2**.
- **seed2024, `k=1.1`** (`n=4`): `PAC_GT(1)` dalam ±5 pp batas = 2/4, `A0_GT < 1%` = 0/4, salah satu/keduanya = **2/4**.
- **Semua 3 seed, `k=0.9`** (`n=7`): `PAC_GT(1)` dalam ±5 pp batas = 4/7, `A0_GT < 1%` = 1/7, salah satu/keduanya = **5/7**.
- **Semua 3 seed, `k=1.1`** (`n=10`): `PAC_GT(1)` dalam ±5 pp batas = 5/10, `A0_GT < 1%` = 0/10, salah satu/keduanya = **5/10**.

| k | Seed | Kunjungan | A0_GT (%) | PAC_GT(1) (%) | Jarak ke ±5% (pp) | ≤5 pp dari ±5% | A0_GT < 1% | PAC_AI(1 → k) | Tren AI (1 → k) |
|--:|-----:|:----------|----------:|--------------:|------------------:|:--------------:|:----------:|--------------:|:----------------|
| 0.9 | 42 | `P16T_5` | 16.50 | +8.47 | 3.47 | Ya | Tidak | -2.05 → +9.85 | `stabil` → `menurun` |
| 0.9 | 123 | `P10T_4` | 14.30 | +1.55 | 3.45 | Ya | Tidak | -6.83 → +12.66 | `meningkat` → `menurun` |
| 0.9 | 123 | `P16T_3` | 16.50 | +12.71 | 7.71 | Tidak | Tidak | +4.49 → +20.80 | `stabil` → `menurun` |
| 0.9 | 123 | `P16T_5` | 16.50 | +8.47 | 3.47 | Ya | Tidak | -8.79 → +0.87 | `meningkat` → `stabil` |
| 0.9 | 123 | `P18T_2` | 15.26 | +61.62 | 56.62 | Tidak | Tidak | +3.35 → +17.13 | `stabil` → `menurun` |
| 0.9 | 2024 | `P10T_4` | 14.30 | +1.55 | 3.45 | Ya | Tidak | -16.59 → +3.04 | `meningkat` → `stabil` |
| 0.9 | 2024 | `P25T_4` | 0.77 | -48.51 | 43.51 | Tidak | Ya | +22.52 → -87.28 | `menurun` → `meningkat` |
| 1.1 | 42 | `P16T_2` | 16.50 | +7.91 | 2.90 | Ya | Tidak | +13.17 → -4.78 | `menurun` → `stabil` |
| 1.1 | 42 | `P16T_3` | 16.50 | +12.71 | 7.71 | Tidak | Tidak | +13.71 → -2.96 | `menurun` → `stabil` |
| 1.1 | 42 | `P16T_5` | 16.50 | +8.47 | 3.47 | Ya | Tidak | -2.05 → -12.92 | `stabil` → `meningkat` |
| 1.1 | 123 | `P10T_5` | 14.30 | +28.28 | 23.28 | Tidak | Tidak | +11.59 → -0.08 | `menurun` → `stabil` |
| 1.1 | 123 | `P16T_2` | 16.50 | +7.91 | 2.90 | Ya | Tidak | +14.95 → -0.67 | `menurun` → `stabil` |
| 1.1 | 123 | `P16T_3` | 16.50 | +12.71 | 7.71 | Tidak | Tidak | +4.49 → -14.19 | `stabil` → `meningkat` |
| 1.1 | 2024 | `P10T_5` | 14.30 | +28.28 | 23.28 | Tidak | Tidak | +11.57 → -4.05 | `menurun` → `stabil` |
| 1.1 | 2024 | `P16T_2` | 16.50 | +7.91 | 2.90 | Ya | Tidak | +9.40 → -6.24 | `menurun` → `meningkat` |
| 1.1 | 2024 | `P16T_3` | 16.50 | +12.71 | 7.71 | Tidak | Tidak | +11.24 → -1.90 | `menurun` → `stabil` |
| 1.1 | 2024 | `P16T_5` | 16.50 | +8.47 | 3.47 | Ya | Tidak | +8.71 → +2.51 | `menurun` → `stabil` |
