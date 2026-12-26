# Ringkasan Evaluasi SK-2 (`resnext50_unet`, 512 × 512 + Horizontal-Flip TTA → 256 × 256)

- **Model Produksi**: `resnext50_unet` | Checkpoint: `best_resnext50_unet_seed123.pth` (`ca8b380db16c`)
- **Konfigurasi**: `input_size=512`, `use_tta=True`, `normalization=imagenet`, proyeksi *bilinear* ke `256 × 256` (`N_total = 65.536`)
- **Logika Evaluasi**: Diimpor langsung dari `backend/app/services/pac.py` dan `backend/app/services/calibration.py`.

## 1. SK-2a — Galat Pengukuran Luas Relatif (27 Citra Uji)

### Model Produksi (`seed 123`, proyeksi 256 × 256)

| Kelompok Luas GT | n | Median RAE | Mean RAE | Bias SRE | Bias (pp) | MAE (pp) | Pearson r |
|:-----------------|--:|-----------:|---------:|---------:|----------:|---------:|----------:|
| `Semua` | 27 | 0.1465 | 0.7189 | +0.5553 | -0.6672 | 1.5799 | 0.9681 |
| `<2%` | 6 | 1.1731 | 2.7023 | +2.7023 | +0.8260 | 0.8260 | 0.3649 |
| `2-20%` | 18 | 0.1452 | 0.1580 | -0.0484 | -0.8022 | 1.6206 | 0.9124 |
| `>20%` | 3 | 0.1274 | 0.1171 | -0.1171 | -2.8437 | 2.8437 | 0.9907 |

### Rata-rata ± SD Tiga Seed (`42, 123, 2024`, resolusi asli 512 × 512 TTA)

| Kelompok Luas GT | n | Median RAE | Mean RAE | Bias SRE | Bias (pp) | MAE (pp) | Pearson r |
|:-----------------|--:|-----------:|---------:|---------:|----------:|---------:|----------:|
| `Semua` | 27 | 0.1975 ± 0.0514 | 0.6798 ± 0.1436 | 0.5344 ± 0.1949 | -0.1929 ± 0.7882 | 1.7586 ± 0.2246 | 0.9570 ± 0.0164 |
| `<2%` | 6 | 1.0402 ± 0.4220 | 2.3938 ± 0.7012 | 2.3439 ± 0.7146 | 0.9280 ± 0.4043 | 0.9666 ± 0.4182 | 0.4278 ± 0.1032 |
| `2-20%` | 18 | 0.1833 ± 0.0407 | 0.2095 ± 0.0440 | 0.0317 ± 0.1025 | -0.3165 ± 0.8428 | 2.0131 ± 0.4278 | 0.8768 ± 0.0539 |
| `>20%` | 3 | 0.0766 ± 0.0526 | 0.0739 ± 0.0470 | -0.0687 ± 0.0555 | -1.6928 ± 1.3311 | 1.8149 ± 1.1325 | 0.9862 ± 0.0160 |

## 2. SK-2b — Galat PAC dan Kecocokan Status Tren (19 Pasangan Kunjungan)

| Kelompok Pasangan | Med \|ΔPAC\| (s123) | Mean \|ΔPAC\| (s123) | Cocok Tren (s123) | Med \|ΔPAC\| (3-seed) | Mean \|ΔPAC\| (3-seed) | Cocok Tren (3-seed) |
|:------------------|---------------------:|----------------------:|------------------:|-----------------------:|-----------------------:|--------------------:|
| `Semua (n=19)` | 8.52 pp | 38.81 pp | 19/19 (100.0%) | 16.12 ± 6.55 pp | 63.73 ± 31.90 pp | 17.33 ± 1.53/19 |
| `A0_GT >= 1% (n=15)` | 6.10 pp | 10.84 pp | 15/15 (100.0%) | 10.85 ± 5.25 pp | 16.48 ± 4.88 pp | 13.33 ± 1.53/15 |
| `A0_GT < 1% (n=4)` | 74.37 pp | 143.67 pp | 4/4 (100.0%) | 189.12 ± 138.29 pp | 240.92 ± 141.22 pp | 4.00 ± 0.00/4 |

### Matriks Konfusi (`seed 123`, n = 19)

| GT \ Pred | menurun | stabil | meningkat |
|:----------|---:|---:|---:|
| `menurun` | 10 | 0 | 0 |
| `stabil` | 0 | 2 | 0 |
| `meningkat` | 0 | 0 | 7 |

### Pasangan dengan Status Tren Tidak Cocok (`seed 123`)

Tidak ada ketidakcocokan status tren pada `seed 123` (19/19 cocok!).

## 3. SK-2c — Sensitivitas Variasi Skala Foto (`k = 0,7`–`1,3`, `seed 123`)

### Tabel C1 — Segmentasi per Faktor Skala (Luka Terpotong Dikeluarkan)

| k | n_valid (keluar) | Mean Dice | Median RAE | Mean RAE |
|--:|:----------------:|----------:|-----------:|---------:|
| 0.7 | 27 (0) | 0.6966 | 0.2546 | 1.0633 |
| 0.8 | 27 (0) | 0.7261 | 0.2074 | 1.2313 |
| 0.9 | 27 (0) | 0.7355 | 0.1741 | 1.3035 |
| 1.0 | 27 (0) | 0.7518 | 0.1465 | 0.7189 |
| 1.1 | 23 (4) | 0.7724 | 0.1431 | 0.7700 |
| 1.2 | 20 (7) | 0.7953 | 0.1487 | 0.7999 |
| 1.3 | 19 (8) | 0.7789 | 0.1910 | 0.8179 |

### Tabel C2 — Efek Skala ke PAC (Semua Pasangan Valid)

| k | n_pair (keluar) | Med \|ΔPAC vs GT(1)\| | Med \|ΔPAC vs semu_AI\| | Med \|ΔPAC vs semu_GT\| | Berubah Tren |
|--:|:---------------:|----------------------:|------------------------:|------------------------:|-------------:|
| 0.7 | 19 (0) | 39.70 pp | 12.77 pp | 6.92 pp | 5/19 |
| 0.8 | 19 (0) | 29.76 pp | 8.02 pp | 7.56 pp | 3/19 |
| 0.9 | 19 (0) | 28.73 pp | 4.06 pp | 7.67 pp | 2/19 |
| 1.0 | 19 (0) | 8.52 pp | 0.00 pp | 8.52 pp | 0/19 |
| 1.1 | 16 (3) | 9.48 pp | 2.50 pp | 10.48 pp | 1/16 |
| 1.2 | 15 (4) | 24.16 pp | 5.83 pp | 10.67 pp | 3/15 |
| 1.3 | 14 (5) | 33.09 pp | 9.01 pp | 25.91 pp | 3/14 |

### Tabel C3 — Subset `A0_GT >= 1%` pada SK-2c

| k | n_pair | Med \|ΔPAC vs GT(1)\| | Med \|ΔPAC vs semu_AI\| | Berubah Tren |
|--:|-------:|----------------------:|------------------------:|-------------:|
| 0.7 | 15 | 20.32 pp | 8.67 pp | 5/15 |
| 0.8 | 15 | 25.88 pp | 5.49 pp | 3/15 |
| 0.9 | 15 | 18.08 pp | 2.92 pp | 2/15 |
| 1.0 | 15 | 6.10 pp | 0.00 pp | 0/15 |
| 1.1 | 13 | 8.94 pp | 2.49 pp | 1/13 |
| 1.2 | 12 | 16.71 pp | 4.22 pp | 3/12 |
| 1.3 | 11 | 26.91 pp | 6.26 pp | 3/11 |

## 4. SK-2d — Kalibrasi Penggaris Dua Titik (`Patient_15, 17, 18`, `seed 123`)

### Luas Per Citra (`%` dan `cm²`, GT vs AI `seed 123`)

| Citra | Dice | Luas GT (%) | Luas AI (%) | RAE (%) | Luas GT (cm²) | Luas AI (cm²) | RAE (cm²) |
|:------|-----:|------------:|------------:|--------:|--------------:|--------------:|----------:|
| `P15T_1` | 0.8675 | 5.75% | 6.59% | 0.1465 | 13.78 | 15.80 | 0.1466 |
| `P15T_2` | 0.8905 | 2.40% | 2.92% | 0.2145 | 5.85 | 7.10 | 0.2137 |
| `P17T_1` | 0.8872 | 5.05% | 5.65% | 0.1175 | 18.04 | 20.16 | 0.1175 |
| `P17T_2` | 0.7368 | 4.83% | 5.38% | 0.1130 | 5.38 | 5.99 | 0.1134 |
| `P18T_1` | 0.6444 | 15.26% | 7.90% | 0.4819 | 27.08 | 14.03 | 0.4819 |
| `P18T_2` | 0.4208 | 5.86% | 6.12% | 0.0456 | 9.54 | 9.98 | 0.0461 |

### Luas Relatif (`%`) vs Terkalibrasi (`cm²`) per Pasangan

| Pasien | PAC Rel GT | PAC Rel AI | ΔPAC Rel | Tren Rel (Cocok) | PAC cm² GT | PAC cm² AI | ΔPAC cm² | Tren cm² (Cocok) |
|:-------|-----------:|-----------:|---------:|:----------------:|-----------:|-----------:|---------:|:----------------:|
| `Patient_15` | +58.18% | +55.71% | -2.47 pp | `menurun`/`menurun` (Ya) | +57.55% | +55.06% | -2.49 pp | `menurun`/`menurun` (Ya) |
| `Patient_17` | +4.35% | +4.73% | +0.38 pp | `stabil`/`stabil` (Ya) | +70.18% | +70.29% | +0.11 pp | `menurun`/`menurun` (Ya) |
| `Patient_18` | +61.62% | +22.53% | -39.09 pp | `menurun`/`menurun` (Ya) | +64.77% | +28.87% | -35.90 pp | `menurun`/`menurun` (Ya) |

### Simulasi Variasi Jarak (`k ∈ {0,8; 0,9; 1,1; 1,2}` pada `T2`)

| Pasien | k | Valid Kal | Drift Relatif (pp) | Flip Rel | Drift cm² (pp) | Flip cm² |
|:-------|--:|:---------:|-------------------:|:--------:|---------------:|:--------:|
| `Patient_15` | 0.8 | Ya | 10.46 | Tidak | 8.67 | Tidak |
| `Patient_15` | 0.9 | Ya | 1.89 | Tidak | 8.16 | Tidak |
| `Patient_15` | 1.1 | Tidak | 6.46 | Tidak | - | - |
| `Patient_15` | 1.2 | Tidak | 12.34 | Tidak | - | - |
| `Patient_17` | 0.8 | Ya | 6.11 | Ya | 13.74 | Tidak |
| `Patient_17` | 0.9 | Ya | 7.48 | Ya | 4.12 | Tidak |
| `Patient_17` | 1.1 | Ya | 0.94 | Ya | 5.4 | Tidak |
| `Patient_17` | 1.2 | Tidak | 31.05 | Ya | - | - |
| `Patient_18` | 0.8 | Ya | 13.20 | Tidak | 21.1 | Tidak |
| `Patient_18` | 0.9 | Ya | 7.80 | Tidak | 7.84 | Tidak |
| `Patient_18` | 1.1 | Tidak | 11.41 | Tidak | - | - |
| `Patient_18` | 1.2 | Tidak | 0.23 | Tidak | - | - |

### Sensitivitas Geser Klik Penggaris (1.000 pengulangan, `seed 123`)

| Citra | Geser (px) | Δpx Dasar | Mean Err cm² (%) | P95 Err cm² (%) | Maks Err cm² (%) |
|:------|-----------:|----------:|-----------------:|----------------:|-----------------:|
| `P15T_1` | 1 | 143.20 | 1.575% | 3.924% | 6.646% |
| `P15T_1` | 2 | 143.20 | 3.161% | 7.911% | 13.671% |
| `P15T_2` | 1 | 106.65 | 2.123% | 5.211% | 9.014% |
| `P15T_2` | 2 | 106.65 | 4.328% | 10.993% | 23.944% |
| `P17T_1` | 1 | 152.24 | 1.575% | 3.919% | 6.200% |
| `P17T_1` | 2 | 152.24 | 2.996% | 7.440% | 12.302% |
| `P17T_2` | 1 | 140.02 | 1.660% | 4.007% | 7.679% |
| `P17T_2` | 2 | 140.02 | 3.401% | 8.347% | 16.027% |
| `P18T_1` | 1 | 55.45 | 4.001% | 9.840% | 18.532% |
| `P18T_1` | 2 | 55.45 | 8.257% | 20.456% | 39.059% |
| `P18T_2` | 1 | 57.88 | 3.801% | 9.324% | 16.934% |
| `P18T_2` | 2 | 57.88 | 7.832% | 18.943% | 42.084% |
