# Ringkasan Kecepatan Segmentasi SK-4 (Bagian B)

- **Arsitektur**: `resnext50_unet` (`input_size=512`, `use_tta=True`, `normalization=imagenet`)
- **Perangkat Inferensi**: CPU (`torch.cuda.is_available() == False`, `_MODEL_DEVICE = cpu`)
- **Checkpoint**: `best_resnext50_unet_seed123.pth` (`ca8b380db16c`)
- **Sampel Uji**: 27 citra uji LUTSeg `split_v2`, masing-masing diulang 5 kali (**135 pengukuran hangat**) setelah 1 *cold start* + 3 pemanasan yang dibuang.
- **Status HTTP 201**: 135 / 135

## Cold Start (Panggilan Pertama Kontainer Baru)

| Metrik | Nilai (ms) | Catatan |
|:--|:--:|:--|
| End-to-end (`POST /visits`) | 6078.18 | Termasuk pemuatan bobot `.pth` ke RAM CPU, dekode citra, inferensi, simpan PNG, & insert PostgreSQL |
| Inferensi model saja (`run_model_segmentation`) | 1053.63 | Prapemrosesan `512x512` (TTA=True) + proyeksi `256x256` + encoding mask PNG |

## Panggilan Hangat (27 citra × 5 pengulangan = 135 observasi)

| Metrik | Mean (ms) | Median (ms) | P95 (ms) | Min (ms) | Maks (ms) |
|:--|--:|--:|--:|--:|--:|
| **End-to-end endpoint (`POST /visits`)** | 1255.63 | 1111.22 | 1704.82 | 934.33 | 1810.27 |
| **Inferensi model saja (`_LAST_INFERENCE_MS`)** | 985.50 | 968.66 | 1144.64 | 817.69 | 1244.99 |

- **Data mentah**: `ml/experiments/sk4/sk4_timing_raw.csv` (139 baris: 1 *cold start*, 3 *warmup*, 135 *warm*).
- **Pembanding GPU**: **Tidak dijalankan** karena kontainer `woundai-backend` dan lingkungan Python host hanya memasang PyTorch CPU (`cuda=False`).
