# Ringkasan Kecepatan Segmentasi SK-4 (Bagian B)

- **Perangkat Inferensi**: CPU (`torch.cuda.is_available() == False`, `_MODEL_DEVICE = cpu`)
- **Checkpoint**: `best_resnet34_unet_split_v2_seed2024.pth` (`588ef784257d`)
- **Sampel Uji**: 27 citra uji LUTSeg `split_v2`, masing-masing diulang 10 kali (**270 pengukuran hangat**) setelah 1 *cold start* + 3 pemanasan yang dibuang.
- **Status HTTP 201**: 270 / 270

## Cold Start (Panggilan Pertama Kontainer Baru)

| Metrik | Nilai (ms) | Catatan |
|:--|:--:|:--|
| End-to-end (`POST /visits`) | 2807.81 | Termasuk pemuatan bobot `.pth` ke RAM CPU, dekode citra, inferensi, simpan PNG, & insert PostgreSQL |
| Inferensi model saja (`run_model_segmentation`) | 267.32 | Prapemrosesan `256x256` + forward pass PyTorch + encoding mask PNG |

## Panggilan Hangat (27 citra × 10 pengulangan = 270 observasi)

| Metrik | Mean (ms) | Median (ms) | P95 (ms) | Min (ms) | Maks (ms) |
|:--|--:|--:|--:|--:|--:|
| **End-to-end endpoint (`POST /visits`)** | 375.62 | 214.09 | 781.79 | 174.45 | 923.69 |
| **Inferensi model saja (`_LAST_INFERENCE_MS`)** | 149.18 | 107.05 | 262.20 | 77.99 | 312.53 |

- **Data mentah**: `ml/experiments/sk4/sk4_timing_raw.csv` (274 baris: 1 *cold start*, 3 *warmup*, 270 *warm*).
- **Pembanding GPU**: **Tidak dijalankan** karena kontainer `woundai-backend` dan lingkungan Python host hanya memasang PyTorch CPU (`torch 2.15.0+cpu` / `2.14.0+cpu`, `cuda=False`).
