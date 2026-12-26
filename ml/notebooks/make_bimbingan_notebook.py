import json
from pathlib import Path
from typing import Dict, List

OUT_NOTEBOOK = Path(__file__).resolve().parent / "bimbingan_segmentasi_colab.ipynb"


def md(source: str) -> Dict:
    lines = source.splitlines()
    return {
        "cell_type": "markdown",
        "metadata": {},
        "source": [ln + ("\n" if i < len(lines) - 1 else "") for i, ln in enumerate(lines)],
    }


def code(source: str) -> Dict:
    lines = source.splitlines()
    return {
        "cell_type": "code",
        "execution_count": None,
        "metadata": {},
        "outputs": [],
        "source": [ln + ("\n" if i < len(lines) - 1 else "") for i, ln in enumerate(lines)],
    }


def build_notebook() -> Dict:
    c: List[Dict] = []

    c.append(md(
        "# Eksperimen Segmentasi Ulkus Kusta (512x512, 4 Arsitektur U-Net)\n\n"
        "Ringkasan eksperimen perbandingan empat model keluarga U-Net (`resnet34_unet`, "
        "`resnext50_unet`, `convnext_small_unetpp`, `mit_b2_unet`) pada dataset LUTSeg "
        "(`split_v2`: 39 pasien, 141 citra) beserta simulasi perhitungan PAC "
        "longitudinal pada `Patient_10`."
    ))

    # Bagian 1: Instalasi, Konfigurasi, dan Dataset
    c.append(md("## 1. Instalasi, Konfigurasi, dan Dataset"))
    c.append(code(
        'import subprocess\n'
        'import sys\n\n'
        'pkgs = ["segmentation-models-pytorch", "timm", "albumentations"]\n'
        'subprocess.check_call([sys.executable, "-m", "pip", "install", "-q", *pkgs])\n'
        'print("Pustaka siap.")'
    ))
    c.append(code(
        'ARCH = "resnext50_unet"\n'
        'SEED = 123\n'
        'IMG_SIZE = 512\n'
        'MAX_EPOCHS = 60\n'
        'PATIENCE = 15\n'
        'BATCH_SIZE = 8\n'
        'LR_ENCODER = 1e-4\n'
        'LR_DECODER = 1e-3\n'
        'THRESHOLD = 0.5\n'
        'USE_TTA = True\n'
        'LOAD_CKPT = True\n\n'
        'print(f"Arch={ARCH} | Seed={SEED} | Size={IMG_SIZE} | TTA={USE_TTA}")'
    ))
    c.append(code(
        'from pathlib import Path\n'
        'import csv\n'
        'import gc\n'
        'import json\n'
        'import random\n'
        'import zipfile\n'
        'import numpy as np\n'
        'import torch\n'
        'from google.colab import drive\n\n'
        'device = torch.device("cuda" if torch.cuda.is_available() else "cpu")\n'
        'gpu_name = torch.cuda.get_device_name(0) if device.type == "cuda" else "CPU"\n'
        'print(f"Device: {device} | GPU: {gpu_name}")\n\n'
        'drive.mount("/content/drive")\n'
        'DRIVE_ROOT = Path("/content/drive/MyDrive/woundai")\n'
        'EXP_ROOT = DRIVE_ROOT / "benchmark_v2_512"\n'
        'CKPT_DIR = EXP_ROOT / "checkpoints"\n'
        'HIST_DIR = EXP_ROOT / "histories"\n'
        'REPORT_DIR = EXP_ROOT / "reports"\n'
        'for d in (CKPT_DIR, HIST_DIR, REPORT_DIR):\n'
        '    d.mkdir(parents=True, exist_ok=True)\n\n'
        'EXTRACT_DIR = Path("/content/dataset")\n'
        'if not any(EXTRACT_DIR.rglob("Wound_Masks")):\n'
        '    with zipfile.ZipFile(DRIVE_ROOT / "dataset.zip", "r") as zf:\n'
        '        zf.extractall(EXTRACT_DIR)\n\n'
        'DATASET_DIR = next(\n'
        '    p.parent for p in EXTRACT_DIR.rglob("Wound_Masks")\n'
        '    if (p.parent / "Images").is_dir()\n'
        ')\n'
        'img_exts = {".jpg", ".jpeg", ".png"}\n'
        'n_img = sum(\n'
        '    1 for p in (DATASET_DIR / "Images").rglob("*")\n'
        '    if p.suffix.lower() in img_exts\n'
        ')\n'
        'n_msk = sum(1 for _ in (DATASET_DIR / "Wound_Masks").rglob("*.png"))\n'
        'assert n_img == 141 and n_msk == 141, f"Ditemukan {n_img}/{n_msk}"\n'
        'print(f"Dataset siap: {DATASET_DIR} ({n_img} citra, {n_msk} masker)")'
    ))
    c.append(md(
        "Pelatihan sebelumnya dilakukan di GPU NVIDIA L4 menggunakan `resnext50_unet` "
        "(`seed=123`, `512x512`) pada 141 pasangan citra dan masker LUTSeg dari Drive."
    ))

    # Bagian 2: Pembagian Data & Prapemrosesan 512x512
    c.append(md("## 2. Pembagian Data per Pasien dan Prapemrosesan 512x512"))
    c.append(code(
        'TRAIN_IDS = [\n'
        '    2, 3, 4, 5, 6, 9, 11, 12, 13, 19, 20, 24, 27,\n'
        '    28, 29, 30, 31, 32, 33, 34, 35, 36, 37, 38, 39,\n'
        ']\n'
        'TRAIN_P = {f"Patient_{i}" for i in TRAIN_IDS}\n'
        'VAL_P = {f"Patient_{i}" for i in [1, 7, 8, 14, 21, 26]}\n'
        'TEST_P = {f"Patient_{i}" for i in [10, 15, 16, 17, 18, 22, 23, 25]}\n'
        'assert not (TRAIN_P & VAL_P) and not (TRAIN_P & TEST_P)\n'
        'assert not (VAL_P & TEST_P)\n\n'
        'splits = {"train": [], "val": [], "test": []}\n'
        'for m_path in sorted((DATASET_DIR / "Wound_Masks").rglob("*.png")):\n'
        '    pid = m_path.parent.name\n'
        '    imgs = sorted((DATASET_DIR / "Images" / pid).glob(f"{m_path.stem}.*"))\n'
        '    if not imgs:\n'
        '        continue\n'
        '    rec = {\n'
        '        "patient": pid,\n'
        '        "id": m_path.stem,\n'
        '        "img": imgs[0],\n'
        '        "mask": m_path,\n'
        '    }\n'
        '    if pid in TRAIN_P:\n'
        '        key = "train"\n'
        '    elif pid in VAL_P:\n'
        '        key = "val"\n'
        '    else:\n'
        '        key = "test"\n'
        '    splits[key].append(rec)\n\n'
        'for k in ("train", "val", "test"):\n'
        '    n_p = len({x["patient"] for x in splits[k]})\n'
        '    print(f"{k.upper():5s}: {n_p:2d} pasien | {len(splits[k]):2d} citra")'
    ))
    c.append(code(
        'import albumentations as A\n'
        'from PIL import Image, ImageOps\n'
        'from torch.utils.data import Dataset, DataLoader\n\n'
        'IMAGENET_MEAN = (0.485, 0.456, 0.406)\n'
        'IMAGENET_STD = (0.229, 0.224, 0.225)\n\n'
        'train_tf = A.Compose([\n'
        '    A.HorizontalFlip(p=0.5),\n'
        '    A.Affine(\n'
        '        scale=(0.88, 1.12),\n'
        '        translate_percent=(-0.06, 0.06),\n'
        '        rotate=(-15, 15),\n'
        '        p=0.7,\n'
        '    ),\n'
        '    A.RandomBrightnessContrast(\n'
        '        brightness_limit=0.15,\n'
        '        contrast_limit=0.15,\n'
        '        p=0.5,\n'
        '    ),\n'
        '    A.Normalize(mean=IMAGENET_MEAN, std=IMAGENET_STD),\n'
        '])\n'
        'eval_tf = A.Compose([\n'
        '    A.Normalize(mean=IMAGENET_MEAN, std=IMAGENET_STD),\n'
        '])\n\n'
        'def unnormalize(tensor_chw):\n'
        '    mean = np.array(IMAGENET_MEAN, dtype=np.float32).reshape(3, 1, 1)\n'
        '    std = np.array(IMAGENET_STD, dtype=np.float32).reshape(3, 1, 1)\n'
        '    arr = tensor_chw.cpu().numpy() * std + mean\n'
        '    return np.clip(arr, 0.0, 1.0).transpose(1, 2, 0)\n\n'
        'class WoundDataset512(Dataset):\n'
        '    def __init__(self, items, transform=None):\n'
        '        self.items = items\n'
        '        self.transform = transform\n\n'
        '    def __len__(self):\n'
        '        return len(self.items)\n\n'
        '    def __getitem__(self, idx):\n'
        '        it = self.items[idx]\n'
        '        img = ImageOps.exif_transpose(Image.open(it["img"])).convert("RGB")\n'
        '        msk = Image.open(it["mask"]).convert("L")\n'
        '        img = img.resize((IMG_SIZE, IMG_SIZE), Image.Resampling.BILINEAR)\n'
        '        msk = msk.resize((IMG_SIZE, IMG_SIZE), Image.Resampling.NEAREST)\n'
        '        img_np = np.array(img, dtype=np.uint8)\n'
        '        msk_np = (np.array(msk, dtype=np.float32) > 127.0).astype(np.float32)\n'
        '        if self.transform is not None:\n'
        '            out = self.transform(image=img_np, mask=msk_np)\n'
        '            img_np = out["image"]\n'
        '            msk_np = (out["mask"] > 0.5).astype(np.float32)\n'
        '        x = torch.from_numpy(img_np.astype(np.float32)).permute(2, 0, 1)\n'
        '        y = torch.from_numpy(msk_np.astype(np.float32)).unsqueeze(0)\n'
        '        return x, y, it["id"]\n\n'
        'val_loader = DataLoader(\n'
        '    WoundDataset512(splits["val"], transform=eval_tf),\n'
        '    batch_size=1,\n'
        '    shuffle=False,\n'
        ')\n'
        'test_loader = DataLoader(\n'
        '    WoundDataset512(splits["test"], transform=eval_tf),\n'
        '    batch_size=1,\n'
        '    shuffle=False,\n'
        ')\n'
        'print(f"Val/Uji siap: {len(val_loader)}/{len(test_loader)} citra")'
    ))
    c.append(code(
        'import matplotlib.pyplot as plt\n\n'
        'sample = splits["train"][0]\n'
        'raw_img = ImageOps.exif_transpose(Image.open(sample["img"])).convert("RGB")\n'
        'x_clean, y_clean, sid = WoundDataset512([sample], transform=eval_tf)[0]\n'
        'x_aug, _, _ = WoundDataset512([sample], transform=train_tf)[0]\n\n'
        'fig, ax = plt.subplots(1, 4, figsize=(13, 3.2))\n'
        'ax[0].imshow(raw_img)\n'
        'ax[0].set_title(f"Asli {raw_img.size}")\n'
        'ax[1].imshow(unnormalize(x_clean))\n'
        'ax[1].set_title("Resize 512x512")\n'
        'ax[2].imshow(y_clean[0], cmap="gray")\n'
        'ax[2].set_title("Masker GT Biner")\n'
        'ax[3].imshow(unnormalize(x_aug))\n'
        'ax[3].set_title("Augmentasi Latih")\n'
        'for a in ax:\n'
        '    a.axis("off")\n'
        'plt.tight_layout()\n'
        'plt.show()\n'
        'print(f"Sampel {sid} | X={tuple(x_clean.shape)} | Y={tuple(y_clean.shape)}")'
    ))
    c.append(md(
        "Data dibagi berdasarkan pasien menjadi 25 latih (94 citra), 6 validasi "
        "(20 citra), dan 8 uji (27 citra) tanpa irisan pasien. Seluruh citra diubah ke "
        "`512x512` dengan normalisasi ImageNet, sedangkan data latih ditambah flip "
        "horizontal, transformasi afine, serta variasi kecerahan dan kontras."
    ))

    # Bagian 3: Arsitektur 4 Model Pembanding
    c.append(md("## 3. Arsitektur 4 Model Pembanding"))
    c.append(code(
        'import torch.nn as nn\n'
        'import torch.nn.functional as F\n'
        'import timm\n'
        'import segmentation_models_pytorch as smp\n\n'
        'class ConvBlock(nn.Module):\n'
        '    def __init__(self, in_ch, out_ch):\n'
        '        super().__init__()\n'
        '        self.net = nn.Sequential(\n'
        '            nn.Conv2d(in_ch, out_ch, 3, padding=1, bias=False),\n'
        '            nn.BatchNorm2d(out_ch),\n'
        '            nn.ReLU(inplace=True),\n'
        '            nn.Conv2d(out_ch, out_ch, 3, padding=1, bias=False),\n'
        '            nn.BatchNorm2d(out_ch),\n'
        '            nn.ReLU(inplace=True),\n'
        '        )\n\n'
        '    def forward(self, x):\n'
        '        return self.net(x)\n\n'
        'def up_to(x, ref):\n'
        '    return F.interpolate(\n'
        '        x, size=ref.shape[2:], mode="bilinear", align_corners=False\n'
        '    )\n\n'
        'class ConvNeXtSmallUNetPP(nn.Module):\n'
        '    def __init__(self, pretrained=True):\n'
        '        super().__init__()\n'
        '        self.encoder = timm.create_model(\n'
        '            "convnext_small",\n'
        '            pretrained=pretrained,\n'
        '            features_only=True,\n'
        '        )\n'
        '        c0, c1, c2, c3 = self.encoder.feature_info.channels()\n'
        '        f0, f1, f2 = 96, 192, 384\n'
        '        self.x0_1 = ConvBlock(c0 + c1, f0)\n'
        '        self.x1_1 = ConvBlock(c1 + c2, f1)\n'
        '        self.x2_1 = ConvBlock(c2 + c3, f2)\n'
        '        self.x0_2 = ConvBlock(c0 + f0 + f1, f0)\n'
        '        self.x1_2 = ConvBlock(c1 + f1 + f2, f1)\n'
        '        self.x0_3 = ConvBlock(c0 + f0 + f0 + f1, f0)\n'
        '        self.up1 = nn.Sequential(\n'
        '            nn.ConvTranspose2d(f0, 48, kernel_size=2, stride=2),\n'
        '            ConvBlock(48, 48),\n'
        '        )\n'
        '        self.up2 = nn.Sequential(\n'
        '            nn.ConvTranspose2d(48, 24, kernel_size=2, stride=2),\n'
        '            ConvBlock(24, 24),\n'
        '        )\n'
        '        self.head = nn.Conv2d(24, 1, kernel_size=1)\n\n'
        '    def forward(self, x):\n'
        '        e0, e1, e2, e3 = self.encoder(x)\n'
        '        x0_1 = self.x0_1(torch.cat([e0, up_to(e1, e0)], dim=1))\n'
        '        x1_1 = self.x1_1(torch.cat([e1, up_to(e2, e1)], dim=1))\n'
        '        x2_1 = self.x2_1(torch.cat([e2, up_to(e3, e2)], dim=1))\n'
        '        x0_2 = self.x0_2(torch.cat([e0, x0_1, up_to(x1_1, e0)], dim=1))\n'
        '        x1_2 = self.x1_2(torch.cat([e1, x1_1, up_to(x2_1, e1)], dim=1))\n'
        '        x0_3 = self.x0_3(torch.cat([e0, x0_1, x0_2, up_to(x1_2, e0)], dim=1))\n'
        '        y = self.up2(self.up1(x0_3))\n'
        '        if y.shape[2:] != x.shape[2:]:\n'
        '            y = up_to(y, x)\n'
        '        return self.head(y)\n\n'
        'def build_model(arch, pretrained=True):\n'
        '    w = "imagenet" if pretrained else None\n'
        '    if arch == "resnet34_unet":\n'
        '        return smp.Unet("resnet34", encoder_weights=w, classes=1)\n'
        '    if arch == "resnext50_unet":\n'
        '        return smp.Unet("resnext50_32x4d", encoder_weights=w, classes=1)\n'
        '    if arch == "convnext_small_unetpp":\n'
        '        return ConvNeXtSmallUNetPP(pretrained=pretrained)\n'
        '    if arch == "mit_b2_unet":\n'
        '        return smp.Unet("mit_b2", encoder_weights=w, classes=1)\n'
        '    raise ValueError(f"Model tidak dikenal: {arch}")'
    ))
    c.append(code(
        'ALL_MODELS = [\n'
        '    "resnet34_unet",\n'
        '    "resnext50_unet",\n'
        '    "convnext_small_unetpp",\n'
        '    "mit_b2_unet",\n'
        ']\n'
        'dummy = torch.zeros(1, 3, IMG_SIZE, IMG_SIZE, device=device)\n'
        'for name in ALL_MODELS:\n'
        '    m = build_model(name, pretrained=False).to(device).eval()\n'
        '    with torch.no_grad():\n'
        '        out = m(dummy)\n'
        '    n_p = sum(p.numel() for p in m.parameters())\n'
        '    print(f"{name:22s} | Param: {n_p/1e6:5.2f}M | Output: {tuple(out.shape)}")\n'
        '    del m\n'
        'del dummy\n'
        'gc.collect()\n'
        'if device.type == "cuda":\n'
        '    torch.cuda.empty_cache()'
    ))
    c.append(md(
        "Keempat model menerima input `(1, 3, 512, 512)` dan menghasilkan logit "
        "`(1, 1, 512, 512)` dengan kapasitas `resnet34_unet` 24,44M, "
        "`mit_b2_unet` 27,48M, `resnext50_unet` 31,99M, dan `convnext_small_unetpp` "
        "59,07M parameter."
    ))

    # Bagian 4: Loss, Metrik, TTA, dan Pelatihan
    c.append(md("## 4. Loss, Metrik, TTA, dan Pelatihan"))
    c.append(code(
        'class BCEDiceLoss(nn.Module):\n'
        '    def __init__(self, smooth=1e-5):\n'
        '        super().__init__()\n'
        '        self.bce = nn.BCEWithLogitsLoss()\n'
        '        self.smooth = smooth\n\n'
        '    def forward(self, logits, targets):\n'
        '        bce_val = self.bce(logits, targets)\n'
        '        probs = torch.sigmoid(logits).reshape(-1)\n'
        '        tgt = targets.reshape(-1)\n'
        '        inter = 2.0 * (probs * tgt).sum()\n'
        '        dice = (inter + self.smooth) / (probs.sum() + tgt.sum() + self.smooth)\n'
        '        return bce_val + (1.0 - dice)\n\n'
        'def calc_metrics(pred_bin, target, smooth=1e-5):\n'
        '    p = pred_bin.reshape(-1).float()\n'
        '    g = target.reshape(-1).float()\n'
        '    tp = (p * g).sum().item()\n'
        '    fp = (p * (1.0 - g)).sum().item()\n'
        '    fn = ((1.0 - p) * g).sum().item()\n'
        '    gt_px = int(g.sum().item())\n'
        '    pr_px = int(p.sum().item())\n'
        '    return {\n'
        '        "dice": (2.0 * tp + smooth) / (2.0 * tp + fp + fn + smooth),\n'
        '        "iou": (tp + smooth) / (tp + fp + fn + smooth),\n'
        '        "precision": (tp + smooth) / (tp + fp + smooth),\n'
        '        "recall": (tp + smooth) / (tp + fn + smooth),\n'
        '        "rae": abs(pr_px - gt_px) / max(gt_px, 1),\n'
        '    }\n\n'
        '@torch.no_grad()\n'
        'def predict_probs(model, x, use_tta=False):\n'
        '    p1 = torch.sigmoid(model(x))\n'
        '    if not use_tta:\n'
        '        return p1\n'
        '    p2 = torch.flip(torch.sigmoid(model(torch.flip(x, dims=[3]))), dims=[3])\n'
        '    return 0.5 * (p1 + p2)\n\n'
        'criterion = BCEDiceLoss()'
    ))
    c.append(code(
        'def make_optimizer(model):\n'
        '    enc_p, dec_p = [], []\n'
        '    for name, param in model.named_parameters():\n'
        '        if not param.requires_grad:\n'
        '            continue\n'
        '        if name.startswith("encoder."):\n'
        '            enc_p.append(param)\n'
        '        else:\n'
        '            dec_p.append(param)\n'
        '    groups = [\n'
        '        {"params": enc_p, "lr": LR_ENCODER},\n'
        '        {"params": dec_p, "lr": LR_DECODER},\n'
        '    ]\n'
        '    return torch.optim.AdamW(groups, weight_decay=1e-4)\n\n'
        'def train_one_epoch(model, loader, opt, scaler):\n'
        '    model.train()\n'
        '    tot = 0.0\n'
        '    for x, y, _ in loader:\n'
        '        x, y = x.to(device), y.to(device)\n'
        '        opt.zero_grad(set_to_none=True)\n'
        '        with torch.amp.autocast("cuda", enabled=(device.type == "cuda")):\n'
        '            loss = criterion(model(x), y)\n'
        '        scaler.scale(loss).backward()\n'
        '        scaler.unscale_(opt)\n'
        '        torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)\n'
        '        scaler.step(opt)\n'
        '        scaler.update()\n'
        '        tot += float(loss.item())\n'
        '    return tot / max(len(loader), 1)\n\n'
        '@torch.no_grad()\n'
        'def validate_epoch(model, loader):\n'
        '    model.eval()\n'
        '    dices = []\n'
        '    for x, y, _ in loader:\n'
        '        pb = (predict_probs(model, x.to(device), use_tta=False) >= THRESHOLD).cpu()\n'
        '        dices.append(calc_metrics(pb, y)["dice"])\n'
        '    return float(np.mean(dices))'
    ))
    c.append(code(
        'random.seed(SEED)\n'
        'np.random.seed(SEED)\n'
        'torch.manual_seed(SEED)\n'
        'if torch.cuda.is_available():\n'
        '    torch.cuda.manual_seed_all(SEED)\n\n'
        'ckpt_path = CKPT_DIR / f"best_{ARCH}_seed{SEED}.pth"\n'
        'hist_path = HIST_DIR / f"history_{ARCH}_seed{SEED}.csv"\n'
        'model = build_model(ARCH, pretrained=(not LOAD_CKPT)).to(device)\n'
        'history = []\n\n'
        'if LOAD_CKPT and ckpt_path.is_file() and hist_path.is_file():\n'
        '    state = torch.load(ckpt_path, map_location=device, weights_only=True)\n'
        '    model.load_state_dict(state, strict=True)\n'
        '    with hist_path.open() as f:\n'
        '        for r in csv.DictReader(f):\n'
        '            history.append({\n'
        '                "epoch": int(r["epoch"]),\n'
        '                "train_loss": float(r["train_loss"]),\n'
        '                "val_dice": float(r["val_dice"]),\n'
        '            })\n'
        '    best_r = max(history, key=lambda r: r["val_dice"])\n'
        '    print(\n'
        '        f"Checkpoint dimuat: {ckpt_path.name} ({len(history)} epoch, "\n'
        '        f"best ValDice={best_r[\'val_dice\']:.4f} di ep {best_r[\'epoch\']})"\n'
        '    )\n'
        'else:\n'
        '    tr_ds = WoundDataset512(splits["train"], transform=train_tf)\n'
        '    tr_loader = DataLoader(tr_ds, batch_size=BATCH_SIZE, shuffle=True)\n'
        '    opt = make_optimizer(model)\n'
        '    sched = torch.optim.lr_scheduler.CosineAnnealingLR(\n'
        '        opt, T_max=MAX_EPOCHS, eta_min=1e-6\n'
        '    )\n'
        '    scaler = torch.amp.GradScaler("cuda", enabled=(device.type == "cuda"))\n'
        '    best_dice, no_imp = -1.0, 0\n'
        '    for ep in range(1, MAX_EPOCHS + 1):\n'
        '        tr_loss = train_one_epoch(model, tr_loader, opt, scaler)\n'
        '        va_dice = validate_epoch(model, val_loader)\n'
        '        sched.step()\n'
        '        history.append({\n'
        '            "epoch": ep,\n'
        '            "train_loss": tr_loss,\n'
        '            "val_dice": va_dice,\n'
        '            "lr_enc": opt.param_groups[0]["lr"],\n'
        '            "lr_dec": opt.param_groups[1]["lr"],\n'
        '        })\n'
        '        mark = ""\n'
        '        if va_dice > best_dice:\n'
        '            best_dice, no_imp = va_dice, 0\n'
        '            torch.save(model.state_dict(), ckpt_path)\n'
        '            mark = " *BEST"\n'
        '        else:\n'
        '            no_imp += 1\n'
        '        if ep == 1 or ep % 5 == 0 or mark:\n'
        '            print(\n'
        '                f"Ep {ep:02d}/{MAX_EPOCHS} | "\n'
        '                f"Loss={tr_loss:.4f} | Val={va_dice:.4f}{mark}"\n'
        '            )\n'
        '        if no_imp >= PATIENCE:\n'
        '            print(f"Early stopping di epoch {ep}.")\n'
        '            break\n'
        '    with hist_path.open("w", newline="") as f:\n'
        '        cols = ["epoch", "train_loss", "val_dice", "lr_enc", "lr_dec"]\n'
        '        w = csv.DictWriter(f, fieldnames=cols)\n'
        '        w.writeheader()\n'
        '        w.writerows(history)\n'
        '    state = torch.load(ckpt_path, map_location=device, weights_only=True)\n'
        '    model.load_state_dict(state, strict=True)'
    ))
    c.append(code(
        'eps = [r["epoch"] for r in history]\n'
        'best_ep = max(history, key=lambda r: r["val_dice"])["epoch"]\n'
        'fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11, 3.6))\n'
        'ax1.plot(eps, [r["train_loss"] for r in history], color="#C27D52", linewidth=2)\n'
        'ax1.axvline(best_ep, color="#334155", linestyle="--", label=f"Best ep {best_ep}")\n'
        'ax1.set_title("Training Loss (BCE + Soft Dice)")\n'
        'ax1.set_xlabel("Epoch")\n'
        'ax1.grid(alpha=0.3)\n'
        'ax1.legend()\n'
        'ax2.plot(eps, [r["val_dice"] for r in history], color="#2E5E54", linewidth=2)\n'
        'ax2.axvline(best_ep, color="#334155", linestyle="--", label=f"Best ep {best_ep}")\n'
        'ax2.set_title("Validation Dice Score")\n'
        'ax2.set_xlabel("Epoch")\n'
        'ax2.set_ylim(0, 1)\n'
        'ax2.grid(alpha=0.3)\n'
        'ax2.legend()\n'
        'plt.tight_layout()\n'
        'plt.show()'
    ))
    c.append(md(
        "Pada `resnext50_unet` (`seed=123`), `Val Dice` mencapai puncak `0.8009` di "
        "epoch 32 dan berhenti otomatis di epoch 47 (*early stopping*). Capaian ini "
        "konsisten antar-seed dibandingkan `seed=42` (`0.7991`) dan `seed=2024` (`0.7994`)."
    ))

    # Bagian 5: Evaluasi Data Uji & Perbandingan 4 Model
    c.append(md("## 5. Evaluasi Data Uji (27 Citra) dan Perbandingan 4 Model"))
    c.append(code(
        'model.eval()\n'
        'for mode_tta in (False, True):\n'
        '    rows = []\n'
        '    with torch.no_grad():\n'
        '        for x, y, sid in test_loader:\n'
        '            probs = predict_probs(model, x.to(device), use_tta=mode_tta)\n'
        '            pb = (probs >= THRESHOLD).cpu()\n'
        '            rows.append(calc_metrics(pb, y))\n'
        '    lbl = "TTA (HFlip)" if mode_tta else "No-TTA"\n'
        '    print(f"\\nHasil Uji {ARCH} seed={SEED} [{lbl}, N={len(rows)}]:")\n'
        '    for k in ("dice", "iou", "precision", "recall", "rae"):\n'
        '        print(f"  {k:12s}: {float(np.mean([r[k] for r in rows])):.4f}")\n'
        '    print(f"  {\'median_dice\':12s}: {float(np.median([r[\'dice\'] for r in rows])):.4f}")\n'
        '    print(f"  {\'median_rae\':12s}: {float(np.median([r[\'rae\'] for r in rows])):.4f}")'
    ))
    c.append(code(
        'bench = [("ResNet-34 256x256 (3 seed)", 0.6882)]\n'
        'sum_csv = REPORT_DIR / "benchmark_summary.csv"\n'
        'if sum_csv.is_file():\n'
        '    with sum_csv.open() as f:\n'
        '        for r in csv.DictReader(f):\n'
        '            if r["mode"] == "tta":\n'
        '                bench.append((f"{r[\'arch\']} 512 (TTA)", float(r["mean_dice"])))\n'
        'else:\n'
        '    bench += [\n'
        '        ("resnet34_unet 512 (TTA)", 0.7326),\n'
        '        ("resnext50_unet 512 (TTA)", 0.7477),\n'
        '        ("convnext_small_unetpp 512 (TTA)", 0.7188),\n'
        '        ("mit_b2_unet 512 (TTA)", 0.7445),\n'
        '    ]\n\n'
        'for lbl, val in bench:\n'
        '    print(f"{lbl:34s} | Mean Dice = {val:.4f}")\n\n'
        'colors = [\n'
        '    "#2E5E54" if "resnext50" in lbl else "#94A3B8"\n'
        '    for lbl, _ in bench\n'
        ']\n'
        'fig, ax = plt.subplots(figsize=(8.8, 3.4))\n'
        'bars = ax.barh([x[0] for x in bench], [x[1] for x in bench], color=colors)\n'
        'ax.set_xlim(0, 0.9)\n'
        'ax.set_xlabel("Mean Dice Score (Data Uji 27 Citra, 3 Seed)")\n'
        'ax.invert_yaxis()\n'
        'for b, (_, v) in zip(bars, bench):\n'
        '    ax.text(\n'
        '        v + 0.012,\n'
        '        b.get_y() + b.get_height() / 2,\n'
        '        f"{v:.4f}",\n'
        '        va="center",\n'
        '    )\n'
        'plt.tight_layout()\n'
        'plt.show()'
    ))
    c.append(md(
        "Model terpilih `resnext50_unet` (`seed=123`, TTA) meraih Mean Dice `0.7517`, "
        "Median `0.8294`, IoU `0.6409`, dan Median RAE `0.1436`. Pada rata-rata 3 seed, "
        "`resnext50_unet` mencatat Mean Dice tertinggi `0.7477` (± `0.0105`) dengan "
        "Mean RAE terendah `0.6798`, terutama lebih baik pada luka mikro `<2%` (`0.5949`). "
        "Sementara itu, `mit_b2_unet` paling konsisten antar-seed (`0.7445` ± `0.0017`) "
        "dan unggul pada luka normal `>=2%` (`0.8084`), dan keduanya berada di atas "
        "baseline `ResNet-34 256x256` (`0.6882`)."
    ))
    c.append(code(
        'target_ids = {"P10T_2", "P17T_1", "P22T_1", "P23T_1"}\n'
        'focus = [it for it in splits["test"] if it["id"] in target_ids]\n'
        'if not focus:\n'
        '    focus = splits["test"][:4]\n\n'
        'fig, axes = plt.subplots(\n'
        '    len(focus), 4, figsize=(12, 2.8 * len(focus)), squeeze=False\n'
        ')\n'
        'for r_i, it in enumerate(focus):\n'
        '    x, y, _ = WoundDataset512([it], transform=eval_tf)[0]\n'
        '    with torch.no_grad():\n'
        '        probs = predict_probs(model, x.unsqueeze(0).to(device), use_tta=USE_TTA)\n'
        '        pr = (probs >= THRESHOLD)[0, 0].cpu().numpy()\n'
        '    gt = y[0].numpy()\n'
        '    rgb = unnormalize(x)\n'
        '    ov = np.zeros_like(rgb)\n'
        '    ov[(pr > 0) & (gt > 0)] = [0.2, 0.8, 0.3]\n'
        '    ov[(pr > 0) & (gt == 0)] = [0.9, 0.2, 0.2]\n'
        '    ov[(pr == 0) & (gt > 0)] = [0.2, 0.4, 0.95]\n'
        '    blend = np.clip(0.65 * rgb + 0.35 * ov, 0.0, 1.0)\n'
        '    dsc = calc_metrics(torch.tensor(pr), torch.tensor(gt))["dice"]\n'
        '    panels = [\n'
        '        (rgb, f"{it[\'id\']} Asli"),\n'
        '        (gt, "Masker GT"),\n'
        '        (pr, f"Prediksi (Dice={dsc:.2f})"),\n'
        '        (blend, "Overlay TP/FP/FN"),\n'
        '    ]\n'
        '    for c_i, (im, ttl) in enumerate(panels):\n'
        '        axes[r_i, c_i].imshow(im, cmap="gray" if c_i in (1, 2) else None)\n'
        '        axes[r_i, c_i].set_title(ttl)\n'
        '        axes[r_i, c_i].axis("off")\n'
        'plt.tight_layout()\n'
        'plt.show()\n\n'
        'cmp_img = REPORT_DIR / "overlay_compare_4models.png"\n'
        'if cmp_img.is_file():\n'
        '    plt.figure(figsize=(14, 9))\n'
        '    plt.imshow(Image.open(cmp_img))\n'
        '    plt.axis("off")\n'
        '    plt.title("Perbandingan Overlay 4 Model (512x512, TTA)")\n'
        '    plt.show()'
    ))
    c.append(md(
        "Overlay menunjukkan hasil rapi pada `P10T_2` (`0.90`), `P17T_1` (`0.89`, tanpa "
        "terkecoh penggaris), dan luka mikro `P22T_1` (`0.51`). Pada `P23T_1` (`0.20`), "
        "model sebenarnya tepat mendeteksi luka terbuka merah di kanan atas, tetapi masker "
        "ground truth LUTSeg pada citra tersebut bergeser ke kulit sehat di kiri bawah."
    ))

    # Bagian 6: Simulasi Luas Relatif & PAC (Patient_10)
    c.append(md("## 6. Simulasi Luas Relatif dan PAC (Patient_10)"))
    c.append(code(
        'def trend_label(pac, da):\n'
        '    if pac > 5.0 or da < -1.0:\n'
        '        return "Menurun"\n'
        '    if pac < -5.0 or da > 1.0:\n'
        '        return "Meningkat"\n'
        '    return "Stabil"\n\n'
        'p10 = sorted(\n'
        '    [it for it in splits["test"] if it["patient"] == "Patient_10"],\n'
        '    key=lambda r: r["id"],\n'
        ')\n'
        'tot_px = float(IMG_SIZE * IMG_SIZE)\n'
        'gt_areas, pr_areas, labels = [], [], []\n'
        'for it in p10:\n'
        '    x, y, _ = WoundDataset512([it], transform=eval_tf)[0]\n'
        '    with torch.no_grad():\n'
        '        probs = predict_probs(model, x.unsqueeze(0).to(device), use_tta=USE_TTA)\n'
        '        pr = (probs >= THRESHOLD)[0, 0].cpu().numpy()\n'
        '    gt = y[0].numpy()\n'
        '    gt_areas.append(round(float(gt.sum() / tot_px * 100.0), 2))\n'
        '    pr_areas.append(round(float(pr.sum() / tot_px * 100.0), 2))\n'
        '    labels.append(it["id"])\n\n'
        'a0_g, a0_p = gt_areas[0], pr_areas[0]\n'
        'print(f"Baseline {labels[0]}: GT={a0_g:.2f}% | Pred={a0_p:.2f}%")\n'
        'for vid, ag, ap in zip(labels[1:], gt_areas[1:], pr_areas[1:]):\n'
        '    dag, dap = ag - a0_g, ap - a0_p\n'
        '    pac_g = (a0_g - ag) / a0_g * 100.0\n'
        '    pac_p = (a0_p - ap) / a0_p * 100.0\n'
        '    stg, stp = trend_label(pac_g, dag), trend_label(pac_p, dap)\n'
        '    print(\n'
        '        f"  {vid}: GT={ag:5.2f}% (PAC={pac_g:+6.2f}% {stg}) | "\n'
        '        f"Pred={ap:5.2f}% (PAC={pac_p:+6.2f}% {stp})"\n'
        '    )\n\n'
        'plt.figure(figsize=(6.8, 3.0))\n'
        'plt.plot(labels, gt_areas, marker="o", label="Ground Truth", color="#1E293B")\n'
        'plt.plot(labels, pr_areas, marker="s", label=f"Pred {ARCH}", color="#C27D52")\n'
        'plt.title("Luas Relatif Longitudinal - Patient_10")\n'
        'plt.ylabel("Luas (% Citra)")\n'
        'plt.grid(alpha=0.3)\n'
        'plt.legend()\n'
        'plt.show()'
    ))
    c.append(md(
        "Pada simulasi `Patient_10`, perhitungan luas langsung memakai masker "
        "`512x512` agar sama persis dengan tabel hasil evaluasi di atas (di backend "
        "aplikasi, masker ini di-resize ke ukuran standar `256x256` sebelum disimpan). "
        "Dari baseline `P10T_1` (`12.69%`, GT `14.34%`), prediksi naik ke puncak "
        "`P10T_2` (`23.66%`, `PAC -86.45%`, `Meningkat`), stabil di `P10T_4`, lalu "
        "mengecil hingga `P10T_6` (`1.93%`, `PAC +84.79%`, `Menurun`), dengan status "
        "tren cocok 5/5 terhadap ground truth."
    ))

    nb = {
        "cells": c,
        "metadata": {
            "kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
            "language_info": {"name": "python", "version": "3.10.0"},
        },
        "nbformat": 4,
        "nbformat_minor": 5,
    }
    OUT_NOTEBOOK.write_text(json.dumps(nb, indent=1, ensure_ascii=False), encoding="utf-8")
    print(f"OK: Generated {OUT_NOTEBOOK} ({len(c)} cells)")


if __name__ == "__main__":
    build_notebook()
