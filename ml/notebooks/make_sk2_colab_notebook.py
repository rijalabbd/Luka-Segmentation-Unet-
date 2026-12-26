"""Generator for ml/notebooks/sk2_evaluasi_resnext50_colab.ipynb (Bab 4 SK-2a..SK-2d)."""

from __future__ import annotations

import ast
import json
from pathlib import Path
from typing import Dict, List

OUT_NB = Path(__file__).resolve().parent / "sk2_evaluasi_resnext50_colab.ipynb"


def md(text: str) -> Dict:
    lines = text.splitlines()
    return {
        "cell_type": "markdown",
        "metadata": {},
        "source": [ln + ("\n" if i < len(lines) - 1 else "") for i, ln in enumerate(lines)],
    }


def code(text: str) -> Dict:
    lines = text.splitlines()
    return {
        "cell_type": "code",
        "execution_count": None,
        "metadata": {},
        "outputs": [],
        "source": [ln + ("\n" if i < len(lines) - 1 else "") for i, ln in enumerate(lines)],
    }


def build_notebook() -> Dict:
    cells: List[Dict] = []

    cells.append(md(
        "# Evaluasi SK-2 untuk Bab 4 (`ResNeXt50-UNet`, 512x512 + Horizontal-Flip TTA)\n\n"
        "Notebook ini menjalankan ulang seluruh evaluasi **SK-2a sampai SK-2d** memakai model "
        "terpilih `best_resnext50_unet_seed123.pth` agar semua angka, tabel, dan grafik Bab 4 "
        "dapat direproduksi langsung di Google Colab.\n\n"
        "- **GPU yang disarankan:** **T4** sudah sangat cukup (seluruh evaluasi hanya ~15-30 detik).\n"
        "- **Input dari Google Drive:** `MyDrive/woundai/dataset.zip` serta hasil benchmark di `MyDrive/woundai/benchmark_v2_512/`.\n"
        "- **Output:** disimpan otomatis ke `MyDrive/woundai/sk2_resnext50/`."
    ))

    # Cell 1: Install
    cells.append(md("## 1. Instalasi Pustaka"))
    cells.append(code(
        'import subprocess, sys\n'
        'subprocess.check_call([sys.executable, "-m", "pip", "install", "-q", "segmentation-models-pytorch", "scipy"])\n'
        'print("Pustaka siap dipakai.")'
    ))

    # Cell 2: Mount Drive, GPU check, Dataset, Checkpoint
    cells.append(md("## 2. Hubungkan Google Drive, Cek GPU, & Siapkan Dataset"))
    cells.append(code(
        'from pathlib import Path\n'
        'import csv, json, math, zipfile\n'
        'from collections import defaultdict\n'
        'from types import SimpleNamespace\n'
        'import numpy as np\n'
        'import torch\n'
        'import torch.nn.functional as F\n'
        'from PIL import Image, ImageOps\n'
        'import matplotlib.pyplot as plt\n'
        'from google.colab import drive\n\n'
        'device = torch.device("cuda" if torch.cuda.is_available() else "cpu")\n'
        'gpu_name = torch.cuda.get_device_name(0) if device.type == "cuda" else "CPU"\n'
        'print(f"Perangkat aktif: {device} | {gpu_name}")\n\n'
        'drive.mount("/content/drive")\n'
        'DRIVE_ROOT = Path("/content/drive/MyDrive/woundai")\n'
        'BENCH_ROOT = DRIVE_ROOT / "benchmark_v2_512"\n'
        'CKPT_PATH = BENCH_ROOT / "checkpoints" / "best_resnext50_unet_seed123.pth"\n'
        'BENCH_CSV = BENCH_ROOT / "reports" / "benchmark_per_image.csv"\n'
        'OUT_DIR = DRIVE_ROOT / "sk2_resnext50"\n'
        'OUT_DIR.mkdir(parents=True, exist_ok=True)\n\n'
        'assert CKPT_PATH.is_file(), f"Checkpoint tidak ditemukan: {CKPT_PATH}"\n'
        'assert BENCH_CSV.is_file(), f"CSV benchmark tidak ditemukan: {BENCH_CSV}"\n\n'
        'EXTRACT_DIR = Path("/content/dataset")\n'
        'if not any(EXTRACT_DIR.rglob("Wound_Masks")):\n'
        '    zip_path = DRIVE_ROOT / "dataset.zip"\n'
        '    assert zip_path.is_file(), f"dataset.zip tidak ditemukan: {zip_path}"\n'
        '    with zipfile.ZipFile(zip_path, "r") as zf:\n'
        '        zf.extractall(EXTRACT_DIR)\n\n'
        'DATASET_DIR = next(p.parent for p in EXTRACT_DIR.rglob("Wound_Masks") if (p.parent / "Images").is_dir())\n'
        'print("Dataset:", DATASET_DIR)\n'
        'print("Checkpoint:", CKPT_PATH.name)\n'
        'print("Output folder:", OUT_DIR)'
    ))

    # Cell 3: Load model + domain functions (exact match with backend/)
    cells.append(md(
        "## 3. Muat Model Produksi & Fungsi Pengukuran Sistem\n\n"
        "Model dijalankan pada resolusi `512x512` (normalisasi ImageNet) dengan *Horizontal-Flip TTA*, "
        "lalu peta probabilitasnya diperkecil *bilinear* ke masker standar `256x256` (`N_total = 65.536`) "
        "agar sama persis dengan kode backend WoundAI."
    ))
    cells.append(code(
        'import segmentation_models_pytorch as smp\n\n'
        'TEST_PATIENTS = ["Patient_10", "Patient_15", "Patient_16", "Patient_17", "Patient_18", "Patient_22", "Patient_23", "Patient_25"]\n'
        'TEST_IMAGES = [\n'
        '    "P10T_1", "P10T_2", "P10T_3", "P10T_4", "P10T_5", "P10T_6",\n'
        '    "P15T_1", "P15T_2",\n'
        '    "P16T_1", "P16T_2", "P16T_3", "P16T_4", "P16T_5",\n'
        '    "P17T_1", "P17T_2",\n'
        '    "P18T_1", "P18T_2",\n'
        '    "P22T_1", "P22T_2",\n'
        '    "P23T_1", "P23T_2", "P23T_3", "P23T_4",\n'
        '    "P25T_1", "P25T_2", "P25T_3", "P25T_4",\n'
        ']\n\n'
        'CALIB_POINTS = {\n'
        '    "P15T_1": {"x1": 396.42, "y1": 116.93, "x2": 538.22, "y2": 96.99, "length_cm": 3.0},\n'
        '    "P15T_2": {"x1": 361.21, "y1": 218.93, "x2": 467.60, "y2": 211.45, "length_cm": 3.0},\n'
        '    "P17T_1": {"x1": 420.70, "y1": 126.47, "x2": 572.85, "y2": 121.22, "length_cm": 4.0},\n'
        '    "P17T_2": {"x1": 438.52, "y1": 146.84, "x2": 578.10, "y2": 135.76, "length_cm": 2.0},\n'
        '    "P18T_1": {"x1": 575.73, "y1": 267.53, "x2": 631.16, "y2": 265.87, "length_cm": 1.0},\n'
        '    "P18T_2": {"x1": 565.91, "y1": 211.09, "x2": 623.52, "y2": 216.63, "length_cm": 1.0},\n'
        '}\n\n'
        'IMAGENET_MEAN = np.array([0.485, 0.456, 0.406], dtype=np.float32).reshape(1, 1, 3)\n'
        'IMAGENET_STD = np.array([0.229, 0.224, 0.225], dtype=np.float32).reshape(1, 1, 3)\n'
        'IMG_SIZE = 512\n'
        'CANONICAL_SIZE = 256\n'
        'TOTAL_PX = float(CANONICAL_SIZE * CANONICAL_SIZE)\n\n'
        'model = smp.Unet(encoder_name="resnext50_32x4d", encoder_weights=None, in_channels=3, classes=1).to(device)\n'
        'ckpt = torch.load(CKPT_PATH, map_location=device, weights_only=True)\n'
        'state_dict = ckpt["model_state_dict"] if isinstance(ckpt, dict) and "model_state_dict" in ckpt else ckpt\n'
        'model.load_state_dict(state_dict, strict=True)\n'
        'model.eval()\n'
        'print(f"Model siap | Total parameter: {sum(p.numel() for p in model.parameters()):,}")\n\n'
        '@torch.no_grad()\n'
        'def predict_mask_256(rgb: np.ndarray) -> np.ndarray:\n'
        '    im = Image.fromarray(rgb, mode="RGB").resize((IMG_SIZE, IMG_SIZE), Image.Resampling.BILINEAR)\n'
        '    arr = (np.asarray(im, dtype=np.float32) / 255.0 - IMAGENET_MEAN) / IMAGENET_STD\n'
        '    x = torch.from_numpy(arr.transpose(2, 0, 1)).unsqueeze(0).to(device)\n'
        '    p_orig = torch.sigmoid(model(x))\n'
        '    p_flip = torch.flip(torch.sigmoid(model(torch.flip(x, dims=[3]))), dims=[3])\n'
        '    prob_512 = 0.5 * (p_orig + p_flip)\n'
        '    prob_256 = F.interpolate(prob_512, size=(CANONICAL_SIZE, CANONICAL_SIZE), mode="bilinear", align_corners=False)\n'
        '    return (prob_256.squeeze().cpu().numpy() >= 0.5).astype(np.uint8)\n\n'
        'def calc_area_pct(n_px: int) -> float:\n'
        '    return (float(max(0, n_px)) / TOTAL_PX) * 100.0\n\n'
        'def evaluate_pac_trend(a0: float, at: float, basis: str = "relative"):\n'
        '    delta_a = at - a0\n'
        '    if a0 <= 0:\n'
        '        return delta_a, None, "tidak_dapat_dihitung"\n'
        '    pac = ((a0 - at) / a0) * 100.0\n'
        '    if basis == "relative":\n'
        '        if pac > 5.0 or delta_a < -1.0:\n'
        '            return delta_a, pac, "menurun"\n'
        '        if pac < -5.0 or delta_a > 1.0:\n'
        '            return delta_a, pac, "meningkat"\n'
        '        return delta_a, pac, "stabil"\n'
        '    if pac > 5.0:\n'
        '        return delta_a, pac, "menurun"\n'
        '    if pac < -5.0:\n'
        '        return delta_a, pac, "meningkat"\n'
        '    return delta_a, pac, "stabil"\n\n'
        'def calc_calibration(x1, y1, x2, y2, length_cm, width_px, height_px, n_wound_px):\n'
        '    if not (0 <= length_cm <= 50) or length_cm == 0:\n'
        '        raise ValueError("Panjang penggaris di luar rentang (0, 50] cm.")\n'
        '    if not (0 <= x1 <= width_px and 0 <= x2 <= width_px and 0 <= y1 <= height_px and 0 <= y2 <= height_px):\n'
        '        raise ValueError("Titik penggaris keluar batas foto.")\n'
        '    delta_px = math.hypot(x2 - x1, y2 - y1)\n'
        '    min_px = 0.02 * math.hypot(width_px, height_px)\n'
        '    if delta_px < min_px:\n'
        '        raise ValueError("Jarak titik penggaris terlalu dekat (<2% diagonal).")\n'
        '    s = length_cm / delta_px\n'
        '    area_cm2 = (float(n_wound_px) / TOTAL_PX) * float(width_px * height_px) * (s ** 2)\n'
        '    return round(delta_px, 4), round(s, 6), round(area_cm2, 2)\n\n'
        'def dice_score(pred, gt, eps=1e-5):\n'
        '    tp = float(np.sum((pred == 1) & (gt == 1)))\n'
        '    fp = float(np.sum((pred == 1) & (gt == 0)))\n'
        '    fn = float(np.sum((pred == 0) & (gt == 1)))\n'
        '    return (2.0 * tp + eps) / (2.0 * tp + fp + fn + eps)\n\n'
        'def size_group(area_pct):\n'
        '    if area_pct < 2.0: return "<2%"\n'
        '    if area_pct <= 20.0: return "2-20%"\n'
        '    return ">20%"\n\n'
        'def warp_scale_centered(rgb, mask, k):\n'
        '    h, w = rgb.shape[:2]\n'
        '    ys, xs = np.nonzero(mask > 0)\n'
        '    cx = float(np.mean(xs)) if len(xs) else w / 2.0\n'
        '    cy = float(np.mean(ys)) if len(ys) else h / 2.0\n'
        '    if abs(k - 1.0) < 1e-9:\n'
        '        return rgb.copy(), mask.copy(), False, (cx, cy)\n'
        '    clipped = False\n'
        '    if len(xs):\n'
        '        nx, ny = cx + k * (xs - cx), cy + k * (ys - cy)\n'
        '        clipped = bool(np.any(nx < 0) or np.any(nx > w - 1) or np.any(ny < 0) or np.any(ny > h - 1))\n'
        '    nw, nh = max(1, int(round(w * k))), max(1, int(round(h * k)))\n'
        '    s_rgb = np.asarray(Image.fromarray(rgb).resize((nw, nh), Image.Resampling.BILINEAR), dtype=np.uint8)\n'
        '    s_msk = (np.asarray(Image.fromarray((mask * 255).astype(np.uint8)).resize((nw, nh), Image.Resampling.NEAREST), dtype=np.uint8) > 127).astype(np.uint8)\n'
        '    ox, oy = int(round(cx - cx * k)), int(round(cy - cy * k))\n'
        '    pl, pt, pr, pb = max(0, ox), max(0, oy), max(0, w - (ox + nw)), max(0, h - (oy + nh))\n'
        '    if pl or pt or pr or pb:\n'
        '        mode = "reflect" if (min(nh, nw) > max(pl, pt, pr, pb)) else "edge"\n'
        '        e_rgb = np.pad(s_rgb, ((pt, pb), (pl, pr), (0, 0)), mode=mode)\n'
        '        e_msk = np.pad(s_msk, ((pt, pb), (pl, pr)), mode="constant", constant_values=0)\n'
        '        sx0, sy0 = pl - ox, pt - oy\n'
        '    else:\n'
        '        e_rgb, e_msk, sx0, sy0 = s_rgb, s_msk, -ox, -oy\n'
        '    return e_rgb[sy0:sy0 + h, sx0:sx0 + w].copy(), e_msk[sy0:sy0 + h, sx0:sx0 + w].copy(), clipped, (cx, cy)\n\n'
        'def save_csv(path, rows):\n'
        '    with open(path, "w", newline="", encoding="utf-8") as f:\n'
        '        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))\n'
        '        w.writeheader()\n'
        '        w.writerows(rows)\n\n'
        'print("Fungsi evaluasi siap.")'
    ))

    # Cell 4: SK-2a
    cells.append(md(
        "## 4. SK-2a — Galat Pengukuran Luas Relatif (27 Citra Uji)\n\n"
        "Menghitung `Median RAE`, `Mean RAE`, `Bias SRE`, `Bias (pp)`, `MAE (pp)`, dan `Pearson r` "
        "untuk model produksi (`seed 123`) serta menampilkan diagram sebar luas dokter vs prediksi."
    ))
    cells.append(code(
        'img_by_stem = {p.stem: p for p in (DATASET_DIR / "Images").rglob("*") if p.suffix.lower() in {".jpg", ".jpeg", ".png"}}\n'
        'msk_by_stem = {p.stem: p for p in (DATASET_DIR / "Wound_Masks").rglob("*") if p.suffix.lower() in {".jpg", ".jpeg", ".png"}}\n\n'
        'orig_cache = {}\n'
        'prod_k1 = {}\n'
        'sk2a_rows = []\n\n'
        'for iid in TEST_IMAGES:\n'
        '    pid = f"Patient_{iid.split(\'T_\')[0].lstrip(\'P\')}"\n'
        '    rgb = np.asarray(ImageOps.exif_transpose(Image.open(img_by_stem[iid])).convert("RGB"), dtype=np.uint8)\n'
        '    mk = ImageOps.exif_transpose(Image.open(msk_by_stem[iid])).convert("L")\n'
        '    if mk.size != (rgb.shape[1], rgb.shape[0]):\n'
        '        mk = mk.resize((rgb.shape[1], rgb.shape[0]), Image.Resampling.NEAREST)\n'
        '    gt_orig = (np.asarray(mk, dtype=np.uint8) > 127).astype(np.uint8)\n'
        '    gt_256 = (np.asarray(Image.fromarray((gt_orig * 255).astype(np.uint8)).resize((256, 256), Image.Resampling.NEAREST)) > 127).astype(np.uint8)\n'
        '    pred_256 = predict_mask_256(rgb)\n'
        '    n_gt, n_pred = int(np.sum(gt_256)), int(np.sum(pred_256))\n'
        '    a_gt, a_pred = calc_area_pct(n_gt), calc_area_pct(n_pred)\n'
        '    rae = abs(a_pred - a_gt) / a_gt\n'
        '    sre = (a_pred - a_gt) / a_gt\n'
        '    dpp = a_pred - a_gt\n'
        '    dsc = dice_score(pred_256, gt_256)\n'
        '    grp = size_group(a_gt)\n'
        '    orig_cache[iid] = (rgb, gt_orig)\n'
        '    prod_k1[iid] = {"patient_id": pid, "gt_px": n_gt, "pred_px": n_pred, "a_gt": a_gt, "a_pred": a_pred, "dice": dsc, "rae": rae, "sre": sre, "dpp": dpp, "group": grp}\n'
        '    sk2a_rows.append({"patient_id": pid, "image_id": iid, "size_group": grp, "gt_px": n_gt, "pred_px": n_pred, "a_gt_pct": round(a_gt, 4), "a_pred_pct": round(a_pred, 4), "dice": round(dsc, 4), "rae": round(rae, 4), "sre": round(sre, 4), "diff_pp": round(dpp, 4)})\n\n'
        'save_csv(OUT_DIR / "sk2a_per_image.csv", sk2a_rows)\n\n'
        'print(f"{\'Kelompok\':10s} | {\'n\':>2s} | {\'Med RAE\':>8s} | {\'Mean RAE\':>8s} | {\'Bias SRE\':>8s} | {\'MAE (pp)\':>8s} | {\'r\':>7s}")\n'
        'print("-" * 70)\n'
        'for grp in ["Semua", "<2%", "2-20%", ">20%"]:\n'
        '    sub = [prod_k1[i] for i in TEST_IMAGES if grp == "Semua" or prod_k1[i]["group"] == grp]\n'
        '    r_val = float(np.corrcoef([x["a_gt"] for x in sub], [x["a_pred"] for x in sub])[0, 1])\n'
        '    print(f"{grp:10s} | {len(sub):2d} | {np.median([x[\'rae\'] for x in sub]):8.4f} | {np.mean([x[\'rae\'] for x in sub]):8.4f} | {np.mean([x[\'sre\'] for x in sub]):+8.4f} | {np.mean([abs(x[\'dpp\']) for x in sub]):8.4f} | {r_val:7.4f}")\n\n'
        'a_gt_arr = np.array([prod_k1[i]["a_gt"] for i in TEST_IMAGES])\n'
        'a_ai_arr = np.array([prod_k1[i]["a_pred"] for i in TEST_IMAGES])\n'
        'grps = [prod_k1[i]["group"] for i in TEST_IMAGES]\n'
        'r_all = float(np.corrcoef(a_gt_arr, a_ai_arr)[0, 1])\n'
        'fig, ax = plt.subplots(figsize=(6.4, 5.2), dpi=160)\n'
        'for grp, col in [("<2%", "#c0392b"), ("2-20%", "#1f6f8b"), (">20%", "#2e8b57")]:\n'
        '    m = [g == grp for g in grps]\n'
        '    ax.scatter(a_gt_arr[m], a_ai_arr[m], c=col, label=f"{grp} (n={sum(m)})", s=58, edgecolors="white", linewidths=0.6)\n'
        'lim = max(a_gt_arr.max(), a_ai_arr.max()) * 1.08\n'
        'ax.plot([0, lim], [0, lim], "--", color="#555", lw=1.2, label="Garis ideal y = x")\n'
        'ax.set_xlim(0, lim); ax.set_ylim(0, lim)\n'
        'ax.set_xlabel("Luas Relatif Acuan Dokter (%)")\n'
        'ax.set_ylabel("Luas Relatif Prediksi ResNeXt50-UNet (%)")\n'
        'ax.set_title(f"SK-2a: Perbandingan Luas Luka (27 Citra Uji, r = {r_all:.4f})")\n'
        'ax.grid(alpha=0.25); ax.spines["top"].set_visible(False); ax.spines["right"].set_visible(False); ax.legend()\n'
        'fig.tight_layout()\n'
        'fig.savefig(OUT_DIR / "sk2a_scatter_area_resnext50.png")\n'
        'plt.show()'
    ))

    # Cell 5: SK-2b
    cells.append(md("## 5. SK-2b — Galat PAC & Kecocokan Status Tren (19 Pasangan Kunjungan)"))
    cells.append(code(
        'by_pat = defaultdict(list)\n'
        'for iid in TEST_IMAGES:\n'
        '    pid = prod_k1[iid]["patient_id"]\n'
        '    by_pat[pid].append(iid)\n'
        'pairs = []\n'
        'for pid in TEST_PATIENTS:\n'
        '    lst = sorted(by_pat[pid], key=lambda x: int(x.split("T_")[1]))\n'
        '    for vis in lst[1:]:\n'
        '        pairs.append((pid, lst[0], vis))\n\n'
        'sk2b_rows = []\n'
        'cm = {a: {b: 0 for b in ("menurun", "stabil", "meningkat")} for a in ("menurun", "stabil", "meningkat")}\n'
        'for pid, b_id, v_id in pairs:\n'
        '    _, pac_gt, tr_gt = evaluate_pac_trend(prod_k1[b_id]["a_gt"], prod_k1[v_id]["a_gt"])\n'
        '    _, pac_ai, tr_ai = evaluate_pac_trend(prod_k1[b_id]["a_pred"], prod_k1[v_id]["a_pred"])\n'
        '    dpac = pac_ai - pac_gt\n'
        '    cm[tr_gt][tr_ai] += 1\n'
        '    sk2b_rows.append({"patient_id": pid, "pair_id": f"{b_id}->{v_id}", "a0_gt": round(prod_k1[b_id]["a_gt"], 4), "at_gt": round(prod_k1[v_id]["a_gt"], 4), "a0_ai": round(prod_k1[b_id]["a_pred"], 4), "at_ai": round(prod_k1[v_id]["a_pred"], 4), "pac_gt": round(pac_gt, 4), "pac_ai": round(pac_ai, 4), "abs_dpac": round(abs(dpac), 4), "badge_gt": tr_gt, "badge_ai": tr_ai, "match": tr_gt == tr_ai, "low_baseline": prod_k1[b_id]["a_gt"] < 1.0})\n'
        'save_csv(OUT_DIR / "sk2b_per_pair.csv", sk2b_rows)\n\n'
        'for label, sub in [("Semua (n=19)", sk2b_rows), ("A0 >= 1% (n=15)", [r for r in sk2b_rows if not r["low_baseline"]]), ("A0 < 1% (n=4)", [r for r in sk2b_rows if r["low_baseline"]])]:\n'
        '    adp = [r["abs_dpac"] for r in sub]\n'
        '    ok = sum(r["match"] for r in sub)\n'
        '    print(f"{label:16s} | Med |dPAC|={np.median(adp):6.2f} pp | Mean={np.mean(adp):6.2f} pp | Cocok={ok}/{len(sub)} ({ok/len(sub)*100:.1f}%)")\n\n'
        'print("\\nMatriks Konfusi (GT \\\\ Pred):")\n'
        'for bg in ("menurun", "stabil", "meningkat"):\n'
        '    print(f"  {bg:10s}: {cm[bg]}")'
    ))

    # Cell 6: SK-2c
    cells.append(md(
        "## 6. SK-2c — Sensitivitas Variasi Skala Foto (`k = 0,7` sampai `1,3`)\n\n"
        "Setiap foto diskala ulang terhadap titik tengah masker acuan (`189` inferensi di T4 hanya butuh beberapa detik). "
        "Citra yang lukanya terpotong tepi pada `k > 1` dikeluarkan dari rata-rata utama."
    ))
    cells.append(code(
        'K_LIST = [0.7, 0.8, 0.9, 1.0, 1.1, 1.2, 1.3]\n'
        'by_k = {k: {} for k in K_LIST}\n'
        'sk2c_img_rows, sk2c_pair_rows = [], []\n\n'
        'for k in K_LIST:\n'
        '    for iid in TEST_IMAGES:\n'
        '        if abs(k - 1.0) < 1e-9:\n'
        '            p = prod_k1[iid]\n'
        '            entry = {"k": k, "image_id": iid, "clipped": False, "a_gt": p["a_gt"], "a_pred": p["a_pred"], "dice": p["dice"], "rae": p["rae"]}\n'
        '        else:\n'
        '            rgb, gt_orig = orig_cache[iid]\n'
        '            w_rgb, w_gt, clipped, _ = warp_scale_centered(rgb, gt_orig, k)\n'
        '            w_gt256 = (np.asarray(Image.fromarray((w_gt * 255).astype(np.uint8)).resize((256, 256), Image.Resampling.NEAREST)) > 127).astype(np.uint8)\n'
        '            w_pred256 = predict_mask_256(w_rgb)\n'
        '            ag, ap = calc_area_pct(int(np.sum(w_gt256))), calc_area_pct(int(np.sum(w_pred256)))\n'
        '            entry = {"k": k, "image_id": iid, "clipped": clipped, "a_gt": ag, "a_pred": ap, "dice": dice_score(w_pred256, w_gt256), "rae": abs(ap - ag) / ag if ag > 0 else float("nan")}\n'
        '        by_k[k][iid] = entry\n'
        '        sk2c_img_rows.append({"k": k, "image_id": iid, "clipped": entry["clipped"], "dice": round(entry["dice"], 4), "rae": round(entry["rae"], 4) if not math.isnan(entry["rae"]) else ""})\n\n'
        'print(f"{\'k\':>4s} | {\'n_val\':>5s} | {\'MeanDice\':>8s} | {\'MedRAE\':>7s} | {\'Med dPAC GT1\':>12s} | {\'Med dPAC semuAI\':>15s} | {\'Flip\':>5s}")\n'
        'med_gt1_l, med_ge1_l, med_semu_l = [], [], []\n'
        'for k in K_LIST:\n'
        '    val_i = [x for x in by_k[k].values() if not x["clipped"]]\n'
        '    dg1, dsa, dge1, flips = [], [], [], 0\n'
        '    for pid, b_id, v_id in pairs:\n'
        '        if by_k[k][v_id]["clipped"]:\n'
        '            continue\n'
        '        _, p_gt1, _ = evaluate_pac_trend(prod_k1[b_id]["a_gt"], prod_k1[v_id]["a_gt"])\n'
        '        _, _, tr_ai1 = evaluate_pac_trend(prod_k1[b_id]["a_pred"], prod_k1[v_id]["a_pred"])\n'
        '        _, p_aik, tr_aik = evaluate_pac_trend(prod_k1[b_id]["a_pred"], by_k[k][v_id]["a_pred"])\n'
        '        _, p_sa, _ = evaluate_pac_trend(prod_k1[b_id]["a_pred"], (k * k) * prod_k1[v_id]["a_pred"])\n'
        '        d1, ds = abs(p_aik - p_gt1), abs(p_aik - p_sa)\n'
        '        dg1.append(d1); dsa.append(ds)\n'
        '        if prod_k1[b_id]["a_gt"] >= 1.0: dge1.append(d1)\n'
        '        if tr_aik != tr_ai1: flips += 1\n'
        '        sk2c_pair_rows.append({"k": k, "pair_id": f"{b_id}->{v_id}", "abs_dpac_vs_gt1": round(d1, 4), "abs_dpac_vs_semu_ai": round(ds, 4), "trend_flipped": tr_aik != tr_ai1, "a0_gt_ge_1": prod_k1[b_id]["a_gt"] >= 1.0})\n'
        '    med_gt1_l.append(float(np.median(dg1))); med_ge1_l.append(float(np.median(dge1))); med_semu_l.append(float(np.median(dsa)))\n'
        '    print(f"{k:4.1f} | {len(val_i):2d}/27 | {np.mean([x[\'dice\'] for x in val_i]):8.4f} | {np.median([x[\'rae\'] for x in val_i]):7.4f} | {med_gt1_l[-1]:9.2f} pp | {med_semu_l[-1]:12.2f} pp | {flips:2d}/{len(dg1)}")\n\n'
        'save_csv(OUT_DIR / "sk2c_per_image.csv", sk2c_img_rows)\n'
        'save_csv(OUT_DIR / "sk2c_per_pair.csv", sk2c_pair_rows)\n\n'
        'fig, ax = plt.subplots(figsize=(6.8, 4.4), dpi=160)\n'
        'ax.plot(K_LIST, med_gt1_l, marker="o", lw=2, color="#c0392b", label="Semua pasangan (vs GT k=1)")\n'
        'ax.plot(K_LIST, med_ge1_l, marker="s", lw=2, color="#1f6f8b", label="Subset A₀ ≥ 1% (vs GT k=1)")\n'
        'ax.plot(K_LIST, med_semu_l, marker="^", lw=1.8, ls="--", color="#2e8b57", label="Selisih vs PAC semu AI")\n'
        'ax.axvline(1.0, color="#777", ls=":")\n'
        'ax.set_xticks(K_LIST); ax.set_xlabel("Faktor Skala Foto Kunjungan Lanjutan (k)"); ax.set_ylabel("Median |ΔPAC| (pp)")\n'
        'ax.set_title("SK-2c: Sensitivitas Nilai PAC terhadap Variasi Skala Foto")\n'
        'ax.grid(alpha=0.25); ax.spines["top"].set_visible(False); ax.spines["right"].set_visible(False); ax.legend()\n'
        'fig.tight_layout()\n'
        'fig.savefig(OUT_DIR / "sk2c_scale_pac_resnext50.png")\n'
        'plt.show()'
    ))

    # Cell 7: SK-2d
    cells.append(md(
        "## 7. SK-2d — Kalibrasi Penggaris Dua Titik, Simulasi Jarak, & Geser Klik\n\n"
        "Menguji tiga pasien berpenggaris (`Patient_15`, `Patient_17`, `Patient_18`) untuk membandingkan "
        "mode relatif (`%`) terhadap mode terkalibrasi (`cm²`) serta ketahanan terhadap pergeseran klik `1` dan `2` piksel."
    ))
    cells.append(code(
        'cal_by_id = {}\n'
        'for iid, pt in CALIB_POINTS.items():\n'
        '    rgb, _ = orig_cache[iid]\n'
        '    h, w = rgb.shape[:2]\n'
        '    dpx, s, a_ai_cm2 = calc_calibration(pt["x1"], pt["y1"], pt["x2"], pt["y2"], pt["length_cm"], w, h, prod_k1[iid]["pred_px"])\n'
        '    _, _, a_gt_cm2 = calc_calibration(pt["x1"], pt["y1"], pt["x2"], pt["y2"], pt["length_cm"], w, h, prod_k1[iid]["gt_px"])\n'
        '    cal_by_id[iid] = {"w": w, "h": h, "dpx": dpx, "a_gt_cm2": a_gt_cm2, "a_ai_cm2": a_ai_cm2}\n\n'
        'print("=== Perbandingan Relatif (%) vs Terkalibrasi (cm2) ===")\n'
        'pair_rows = []\n'
        'for pnum in (15, 17, 18):\n'
        '    i1, i2 = f"P{pnum}T_1", f"P{pnum}T_2"\n'
        '    _, pr_gt, br_gt = evaluate_pac_trend(prod_k1[i1]["a_gt"], prod_k1[i2]["a_gt"], "relative")\n'
        '    _, pr_ai, br_ai = evaluate_pac_trend(prod_k1[i1]["a_pred"], prod_k1[i2]["a_pred"], "relative")\n'
        '    _, pc_gt, bc_gt = evaluate_pac_trend(cal_by_id[i1]["a_gt_cm2"], cal_by_id[i2]["a_gt_cm2"], "calibrated")\n'
        '    _, pc_ai, bc_ai = evaluate_pac_trend(cal_by_id[i1]["a_ai_cm2"], cal_by_id[i2]["a_ai_cm2"], "calibrated")\n'
        '    print(f"Patient_{pnum}: Rel GT={pr_gt:+.2f}% ({br_gt}) vs AI={pr_ai:+.2f}% ({br_ai}) | cm2 GT={pc_gt:+.2f}% ({bc_gt}) vs AI={pc_ai:+.2f}% ({bc_ai})")\n'
        '    pair_rows.append({"patient_id": f"Patient_{pnum}", "pac_rel_gt": round(pr_gt, 2), "pac_rel_ai": round(pr_ai, 2), "dpac_rel": round(pr_ai - pr_gt, 2), "pac_cm2_gt": round(pc_gt, 2), "pac_cm2_ai": round(pc_ai, 2), "dpac_cm2": round(pc_ai - pc_gt, 2)})\n'
        'save_csv(OUT_DIR / "sk2d_per_pair.csv", pair_rows)\n\n'
        'SIM_KS = [0.8, 0.9, 1.1, 1.2]\n'
        'sim_rows = []\n'
        'for pnum in (15, 17, 18):\n'
        '    i1, i2 = f"P{pnum}T_1", f"P{pnum}T_2"\n'
        '    rgb2, gt2 = orig_cache[i2]\n'
        '    h2, w2 = rgb2.shape[:2]\n'
        '    pt2 = CALIB_POINTS[i2]\n'
        '    _, base_r, base_br = evaluate_pac_trend(prod_k1[i1]["a_pred"], prod_k1[i2]["a_pred"], "relative")\n'
        '    _, base_c, base_bc = evaluate_pac_trend(cal_by_id[i1]["a_ai_cm2"], cal_by_id[i2]["a_ai_cm2"], "calibrated")\n'
        '    for k in SIM_KS:\n'
        '        w_rgb, _, _, (cx, cy) = warp_scale_centered(rgb2, gt2, k)\n'
        '        mx1, my1 = cx + k * (pt2["x1"] - cx), cy + k * (pt2["y1"] - cy)\n'
        '        mx2, my2 = cx + k * (pt2["x2"] - cx), cy + k * (pt2["y2"] - cy)\n'
        '        npx = int(np.sum(predict_mask_256(w_rgb)))\n'
        '        _, pr_k, br_k = evaluate_pac_trend(prod_k1[i1]["a_pred"], calc_area_pct(npx), "relative")\n'
        '        cal_ok, dr_c, fl_c = True, "", ""\n'
        '        try:\n'
        '            _, _, cm2_k = calc_calibration(mx1, my1, mx2, my2, pt2["length_cm"], w2, h2, npx)\n'
        '            _, pc_k, bc_k = evaluate_pac_trend(cal_by_id[i1]["a_ai_cm2"], cm2_k, "calibrated")\n'
        '            dr_c, fl_c = round(abs(pc_k - base_c), 2), (bc_k != base_bc)\n'
        '        except ValueError:\n'
        '            cal_ok = False\n'
        '        sim_rows.append({"patient_id": f"Patient_{pnum}", "k": k, "cal_valid": cal_ok, "drift_rel_pp": round(abs(pr_k - base_r), 2), "flip_rel": (br_k != base_br), "drift_cm2_pp": dr_c, "flip_cm2": fl_c})\n'
        'save_csv(OUT_DIR / "sk2d_simulasi_jarak.csv", sim_rows)\n\n'
        'rng = np.random.default_rng(123)\n'
        'jit_rows = []\n'
        'print("\\n=== Sensitivitas Geser Klik Penggaris (1.000x, seed=123) ===")\n'
        'for iid, pt in CALIB_POINTS.items():\n'
        '    c = cal_by_id[iid]\n'
        '    for sigma in (1.0, 2.0):\n'
        '        errs = []\n'
        '        for _ in range(1000):\n'
        '            d = rng.normal(0.0, sigma, size=4)\n'
        '            try:\n'
        '                _, _, a_j = calc_calibration(pt["x1"]+d[0], pt["y1"]+d[1], pt["x2"]+d[2], pt["y2"]+d[3], pt["length_cm"], c["w"], c["h"], prod_k1[iid]["pred_px"])\n'
        '                errs.append(abs(a_j - c["a_ai_cm2"]) / c["a_ai_cm2"] * 100.0)\n'
        '            except ValueError:\n'
        '                pass\n'
        '        print(f"  {iid} sigma={sigma:.0f}px | dpx={c[\'dpx\']:.2f} | MeanErr={np.mean(errs):.3f}% | P95={np.percentile(errs, 95):.3f}%")\n'
        '        jit_rows.append({"image_id": iid, "sigma_px": sigma, "delta_px": c["dpx"], "mean_err_pct": round(float(np.mean(errs)), 3), "p95_err_pct": round(float(np.percentile(errs, 95)), 3)})\n'
        'save_csv(OUT_DIR / "sk2d_jitter.csv", jit_rows)\n\n'
        'med_r = [float(np.median([r["drift_rel_pp"] for r in sim_rows if r["k"] == k])) for k in SIM_KS]\n'
        'med_c, cnt_c = [], []\n'
        'for k in SIM_KS:\n'
        '    vs = [float(r["drift_cm2_pp"]) for r in sim_rows if r["k"] == k and r["drift_cm2_pp"] != ""]\n'
        '    med_c.append(float(np.median(vs)) if vs else 0.0); cnt_c.append(len(vs))\n'
        'x = np.arange(len(SIM_KS)); bw = 0.36\n'
        'fig, ax = plt.subplots(figsize=(6.8, 4.4), dpi=160)\n'
        'b1 = ax.bar(x - bw/2, med_r, bw, color="#c0392b", label="Mode A: Relatif (%)")\n'
        'b2 = ax.bar(x + bw/2, med_c, bw, color="#1f6f8b", label="Mode B: Terkalibrasi (cm²)")\n'
        'for bar in b1: ax.text(bar.get_x()+bar.get_width()/2, bar.get_height()+0.5, f"{bar.get_height():.1f}", ha="center", va="bottom", fontsize=8.5)\n'
        'for idx, bar in enumerate(b2):\n'
        '    txt = "N/A*" if cnt_c[idx] == 0 else f"{bar.get_height():.1f}"\n'
        '    ax.text(bar.get_x()+bar.get_width()/2, (0.8 if cnt_c[idx]==0 else bar.get_height()+0.5), txt, ha="center", va="bottom", fontsize=8)\n'
        'ax.set_ylim(0, max(max(med_r), max(med_c)) * 1.18)\n'
        'ax.set_xticks(x); ax.set_xticklabels([f"k = {k:.1f}\\n(n_cm²={cnt_c[i]})" for i, k in enumerate(SIM_KS)])\n'
        'ax.set_xlabel("Faktor Skala Foto Kunjungan Kedua (T₂)"); ax.set_ylabel("Median Pergeseran |ΔPAC| (pp)")\n'
        'ax.set_title("SK-2d: Stabilitas PAC Relatif vs Terkalibrasi Penggaris")\n'
        'ax.grid(alpha=0.25); ax.spines["top"].set_visible(False); ax.spines["right"].set_visible(False); ax.legend()\n'
        'fig.text(0.99, 0.01, "*k=1,2: titik penggaris keluar bingkai (ditolak validasi)", ha="right", fontsize=7.5, color="#555")\n'
        'fig.tight_layout(rect=(0, 0.03, 1, 1))\n'
        'fig.savefig(OUT_DIR / "sk2d_rel_vs_cm2_resnext50.png")\n'
        'plt.show()'
    ))

    # Cell 8: Summary of saved files
    cells.append(md("## 8. Ringkasan Berkas Tersimpan di Google Drive"))
    cells.append(code(
        'print("Berkas siap unduh untuk Bab 4:")\n'
        'for p in sorted(OUT_DIR.iterdir()):\n'
        '    print(f" - {p.name} ({p.stat().st_size:,} bytes)")'
    ))

    return {
        "cells": cells,
        "metadata": {
            "kernelspec": {
                "display_name": "Python 3",
                "language": "python",
                "name": "python3",
            },
            "language_info": {
                "name": "python",
                "version": "3.10.12",
            },
        },
        "nbformat": 4,
        "nbformat_minor": 5,
    }


def main() -> None:
    nb = build_notebook()
    # Validate every code cell with ast.parse
    for idx, cell in enumerate(nb["cells"]):
        if cell["cell_type"] == "code":
            src = "".join(cell["source"])
            ast.parse(src, filename=f"cell_{idx}")
    OUT_NB.write_text(json.dumps(nb, indent=2, ensure_ascii=False), encoding="utf-8")
    # Re-parse JSON to verify
    loaded = json.loads(OUT_NB.read_text(encoding="utf-8"))
    n_code = sum(1 for c in loaded["cells"] if c["cell_type"] == "code")
    n_md = sum(1 for c in loaded["cells"] if c["cell_type"] == "markdown")
    print(f"VERIFIED: {OUT_NB} ({n_md} markdown, {n_code} code cells — all AST valid)")


if __name__ == "__main__":
    main()
