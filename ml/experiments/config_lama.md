# Ekstraksi Konfigurasi & Hasil Training Lama (`C:\kuliah\projek akhir\luka proto`)

Sumber bacaan murni (tanpa menjalankan PyTorch/training): `run_experiment.py`, `run_experiment2.py`, `run_experiment2b.py`, `src/train.py`, `src/loss.py`, `src/dataset.py`, `src/preprocessing.py`, `src/evaluate.py`, `outputs/metrics_summary.json`, `outputs/metrics_resnet34.json`, `outputs/metrics_resnet34_01norm.json`, `outputs/experiment2_summary.md`, dan `outputs/experiment2b_summary.md`.

---

## 1. Hiperparameter, Optimasi & Pemilihan Checkpoint

| Parameter | Nilai Persis di Kode Lama | Berkas Sumber |
|:----------|:--------------------------|:--------------|
| **Optimizer** | `torch.optim.AdamW` | `run_experiment.py:157`, `run_experiment2.py:138`, `run_experiment2b.py:132` |
| **Learning rate** | `1e-3` (`0.001`) | `run_experiment.py:99`, `run_experiment2.py:65`, `run_experiment2b.py:66` |
| **Weight decay** | `1e-4` (`0.0001`) | `run_experiment.py:100`, `run_experiment2.py:66`, `run_experiment2b.py:67` |
| **Scheduler** | `ReduceLROnPlateau(optimizer, mode="max", factor=0.5, patience=5)` dipanggil tiap akhir epoch dengan argumen `val_metrics["dice"]` | `src/train.py:107-109, 134` |
| **Batch size** | `8` (dengan loop OOM fallback `[8, 4, 2, 1]`) | `run_experiment.py:97, 162`, `run_experiment2.py:63, 143`, `run_experiment2b.py:64, 137` |
| **Jumlah epoch maksimum** | `40` | `run_experiment.py:98`, `run_experiment2.py:64`, `run_experiment2b.py:65` |
| **Early stopping patience** | `15` epoch (berhenti jika `patience_counter >= 15` tanpa kenaikan `val_dice`) | `run_experiment.py:185`, `run_experiment2.py:169`, `run_experiment2b.py:163`, `src/train.py:149-177` |
| **Kriteria checkpoint terbaik** | `val_dice > best_val_dice` (inisial `-1.0`) | `src/train.py:111, 149` |
| **Presisi mixed precision** | PyTorch AMP FP16 (`use_amp=True`, `torch.amp.GradScaler` & `torch.amp.autocast(device_type="cuda")`) | `src/train.py:32, 105`, semua `run_experiment*.py` |

## 2. Prapemrosesan, Augmentasi, Loss & Threshold

| Komponen | Spesifikasi Persis di Kode Lama | Berkas Sumber |
|:---------|:--------------------------------|:--------------|
| **Ukuran input** | `256 × 256` (`IMAGE_SIZE = 256`) | `src/preprocessing.py:15-16`, semua `run_experiment*.py` |
| **Interpolasi resize** | RGB: `Image.Resampling.BILINEAR`; Mask: `Image.Resampling.NEAREST` lalu binerisasi `mask_np > 127.0` (`{0.0, 1.0}`) | `src/preprocessing.py:25, 37, 40` |
| **Orientasi EXIF** | **Tidak ada** `ImageOps.exif_transpose()` saat membaca citra di training lama | `src/dataset.py:70-71` |
| **Augmentasi (Train saja)** | `SynchronizedWoundAugmentor`: Random Horizontal Flip `p=0.5` (`TF.hflip`) + Random Rotation `uniform(-15.0, +15.0)` derajat (`TF.rotate` dengan `InterpolationMode.BILINEAR` untuk RGB dan `InterpolationMode.NEAREST` untuk mask). Vertical Flip tidak dipakai. Val/Test tanpa augmentasi (`augmentor=None`). | `src/dataset.py:22-46, 56-60, 74-75` |
| **Loss function** | `BCEDiceLoss`: `1.0 * BCEWithLogitsLoss() + 1.0 * DiceLoss(smooth=1e-5)` dihitung atas probabilitas `torch.sigmoid(logits)` (Soft Dice) | `src/loss.py:6-40` |
| **Nilai epsilon (`smooth`)** | `1e-5` pada `DiceLoss` maupun `calculate_metrics()` | `src/loss.py:11, 29, 45` |
| **Threshold biner evaluasi** | `probs > 0.5` setelah `torch.sigmoid(logits)` | `src/train.py:75`, `src/evaluate.py:78` |
| **Normalisasi — `best_resnet34_unet_01norm.pth` (Exp 2B)** | `"zero_one"`: `img_np = np.array(img_resized, dtype=np.float32) / 255.0` (tanpa mean/std ImageNet) | `run_experiment2b.py:82`, `src/preprocessing.py:26` |
| **Normalisasi — varian ImageNet (Exp 2A, `best_resnet34_unet_wound.pth`)** | `"imagenet"`: `(img / 255.0 - [0.485, 0.456, 0.406]) / [0.229, 0.224, 0.225]` | `run_experiment2.py:81, 128`, `src/preprocessing.py:19-20, 27-28` |

## 3. Struktur Checkpoint & State Optimizer

- **Disimpan bersama state optimizer?** **Ya**, `optimizer.state_dict()` disimpan di dalam file `.pth` terbaik (`src/train.py:155-161`).
- **Struktur dictionary `.pth` (`torch.save({...})`)** — tepat 5 key:
  1. `"epoch"` (`int`)
  2. `"model_state_dict"` (`dict`)
  3. `"optimizer_state_dict"` (`dict`)
  4. `"val_dice"` (`float`)
  5. `"val_iou"` (`float`)

## 4. Lingkungan, Hardware, Durasi & Reproduksibilitas

| Aspek | Nilai Tercatat | Berkas Sumber |
|:------|:---------------|:--------------|
| **Versi Python** | `3.11` (disebut pada arsitektur sistem; log stdout run spesifik tidak tersimpan) | `METODOLOGI_DAN_FLOW_SISTEM.md:194` |
| **Versi PyTorch & CUDA** | **tidak ditemukan** di berkas hasil/JSON/markdown (hanya dicetak ke `stdout` saat eksekusi) | `run_experiment*.py:64, 72` |
| **GPU** | `NVIDIA GeForce RTX 3050 Laptop GPU` (4 GB VRAM, Windows), Peak VRAM Exp 1 `871.7 MB`, Exp 2A & 2B `846.8 MB` | `metrics_summary.json:5-7`, `metrics_resnet34*.json:5-7` |
| **Lama training** | Exp 1: `1022.91 s` (`17.05 min`, 40 epoch, best epoch 38); Exp 2A: `526.13 s` (`8.77 min`, 33 epoch, best epoch 18); Exp 2B: `537.26 s` (`8.95 min`, 33 epoch, best epoch 18) | `metrics_summary.json:32-35`, `metrics_resnet34.json:35-38`, `metrics_resnet34_01norm.json:35-38` |
| **Random seed** | `42` (`random.seed(42)`, `np.random.seed(42)`, `torch.manual_seed(42)`, `torch.cuda.manual_seed_all(42)`) | `run_experiment.py:17-21`, `run_experiment2.py:16-20`, `run_experiment2b.py:16-20` |
| **Determinisme cuDNN** | `torch.backends.cudnn.deterministic = True`, `torch.backends.cudnn.benchmark = False` | `run_experiment*.py:22-23` |

## 5. Tabel Hasil Eksperimen Lama (Split v1: 27 Train / 6 Val / 6 Test = 23 Citra Uji)

| Eksperimen | Model & Normalisasi | Best Epoch / Ran | Val Dice (Best) | Test Mean Dice | Test Median Dice | Test Mean IoU | Test Precision | Test Recall | Sumber Berkas |
|:-----------|:--------------------|:----------------:|----------------:|---------------:|-----------------:|--------------:|---------------:|------------:|:--------------|
| **Sanity Baseline** | All-Background (`0`) | - | - | `1.37e-8` | - | `1.37e-8` | `1.0000` | `1.37e-8` | `outputs/metrics_summary.json:37-42`, `outputs/metrics_resnet34.json:40-45` |
| **Exp 1** | Lightweight U-Net (`7,763,041` param, scratch, `[0,1]`) | `38 / 40` | `0.6951` | **`0.5636`** | `0.6165` | `0.4514` | `0.6640` | `0.6353` | `outputs/metrics_summary.json:10-59` |
| **Exp 2A** | ResNet34-UNet (`24,860,105` param, ImageNet pretrained, ImageNet norm) | `18 / 33` | **`0.7849`** | **`0.6884`** | `0.7506` | `0.5727` | `0.6313` | **`0.8693`** | `outputs/metrics_resnet34.json:10-62`, `outputs/experiment2_summary.md:58-73` |
| **Exp 2B** | ResNet34-UNet (`24,860,105` param, ImageNet pretrained, `[0,1]` norm) | `18 / 33` | `0.7745` | **`0.7103`** | **`0.8023`** | **`0.5975`** | **`0.6712`** | `0.8366` | `outputs/metrics_resnet34_01norm.json:10-62`, `outputs/experiment2b_summary.md:32-48`, `ml/reference_metrics.csv` |

*(Penjelas nilai `0.6884` vs `0.7103`: `0.6884` adalah **Test Mean Dice Eksperimen 2A** memakai normalisasi **ImageNet mean/std**, sedangkan `0.7103` (`0.710273` di JSON; `0.710257` saat diverifikasi ulang lewat pipeline PNG backend di `ml/bab4_dice_per_image.md`) adalah **Test Mean Dice Eksperimen 2B** memakai normalisasi **`[0, 1]`** yang kemudian menjadi checkpoint aktif `best_resnet34_unet_01norm.pth`.)*

## 6. Ketidakkonsistenan / Catatan Penting Antar Berkas

1. **Median Relative Area Error Exp 1 (`35.52%` vs `37.60%`)**: `outputs/metrics_summary.json:56` mencatat `median_relative_area_error = 0.35524` (`35.52%`), sedangkan narasi/tabel hardcoded di `outputs/experiment2_summary.md:82,125` dan `outputs/experiment2b_summary.md:67` menulis **`37.60%`**.
2. **Inference Latency Exp 1 (`26.66 ms` vs `4.49 ms`)**: `outputs/metrics_summary.json:57-58` mencatat `mean_inference_time_ms = 26.664 ms` (`median = 8.504 ms`), sedangkan `run_experiment2.py:265`, `run_experiment2b.py:258`, `experiment2_summary.md:129`, dan `experiment2b_summary.md:72` menulis hardcoded **`4.49 ms`**.
3. **Operator Threshold (`>` vs `>=`)**: kode training/evaluasi lama memakai strict greater `probs > 0.5` (`src/train.py:75`, `src/evaluate.py:78`), berbeda sedikit dengan spesifikasi dokumen/backend `>= 0.5` (`unet-segmentation` skill & `backend/app/services/segmentation.py`).
4. **Orientasi EXIF pada Training vs Backend**: `src/dataset.py:70` langsung memanggil `Image.open(...).convert("RGB")` tanpa `ImageOps.exif_transpose()`, sedangkan backend `segmentation.py` selalu memanggil `exif_transpose()` terlebih dahulu (berpotensi memengaruhi foto ponsel yang punya tag orientasi EXIF non-1).
5. **Versi PyTorch & CUDA eksak**: tidak tersimpan di berkas JSON/MD manapun di `luka proto` (kemungkinan terpasang di `.venv` lokal, namun di log hasil tersimpan statusnya **tidak ditemukan**).
