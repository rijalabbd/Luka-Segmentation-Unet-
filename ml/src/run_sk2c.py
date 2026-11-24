import argparse
from collections import defaultdict
import csv
import json
from pathlib import Path
import shutil
import subprocess
import sys
from typing import Any, Callable, Dict, List, Optional, Tuple

import cv2
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from PIL import Image
import torch

SRC_DIR = Path(__file__).resolve().parent
REPO_ROOT = SRC_DIR.parents[1]
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from data import DEFAULT_SPLIT_V2, WoundPreprocessor, load_split_samples
from metrics import calculate_metrics
from models import build_model

DEFAULT_DATASET_DIR = Path(r"C:\kuliah\projek akhir\luka proto\dataset")
DEFAULT_EXP_DIR = REPO_ROOT / "ml" / "experiments"
OUT_DIR = DEFAULT_EXP_DIR / "sk2"
FIG_DIR = OUT_DIR / "figures"

SEEDS = [42, 123, 2024]
PRIMARY_SEED = 2024
K_FACTORS = [0.7, 0.8, 0.9, 1.0, 1.1, 1.2, 1.3]
OVERLAY_FIXED_IDS = [
    "P10T_1",
    "P10T_4",
    "P10T_5",
    "P17T_1",
    "P17T_2",
    "P18T_1",
    "P18T_2",
    "P15T_1",
    "P15T_2",
    "P16T_5",
    "P22T_1",
    "P22T_2",
    "P23T_1",
    "P25T_4",
]
CANVAS_PX = 65536.0
THRESHOLD = 0.5


def _patient_num(patient_id: str) -> int:
    return int(patient_id.split("_")[1])


def _visit_num(time_point: str) -> int:
    return int(time_point[1:])


def _fmt_ms(vals: List[float], digits: int = 4) -> str:
    arr = np.asarray(vals, dtype=np.float64)
    sd = float(np.std(arr, ddof=1)) if len(arr) > 1 else 0.0
    return f"{np.mean(arr):.{digits}f} ± {sd:.{digits}f}"


def _build_pac_evaluator() -> Callable[[List[Tuple[float, float]]], List[Tuple[float, Optional[float], str]]]:
    backend_dir = str(REPO_ROOT / "backend")
    try:
        if backend_dir not in sys.path:
            sys.path.insert(0, backend_dir)
        from app.services.pac import evaluate_pac_and_trend

        def _direct(pairs: List[Tuple[float, float]]) -> List[Tuple[float, Optional[float], str]]:
            out = []
            for a0, at in pairs:
                da, pac, badge, _ = evaluate_pac_and_trend(a0, at)
                out.append((da, pac, badge))
            return out

        return _direct
    except ImportError:
        py_exe = shutil.which("python") or sys.executable
        helper = (
            "import json, sys; "
            f"sys.path.insert(0, {backend_dir!r}); "
            "from app.services.pac import evaluate_pac_and_trend; "
            "pairs = json.loads(sys.stdin.read()); "
            "out = [(da, pac, badge) for da, pac, badge, _ in (evaluate_pac_and_trend(a, b) for a, b in pairs)]; "
            "print(json.dumps(out))"
        )

        def _via_subprocess(pairs: List[Tuple[float, float]]) -> List[Tuple[float, Optional[float], str]]:
            res = subprocess.run(
                [py_exe, "-c", helper],
                input=json.dumps(pairs),
                text=True,
                capture_output=True,
                check=True,
            )
            return [tuple(x) for x in json.loads(res.stdout)]

        return _via_subprocess


def _load_seed_models(exp_dir: Path, device: torch.device) -> Dict[int, torch.nn.Module]:
    models: Dict[int, torch.nn.Module] = {}
    for seed in SEEDS:
        ckpt = exp_dir / f"resnet34_pretrained_zero_one_seed{seed}" / "best_weights.pth"
        if not ckpt.is_file():
            raise FileNotFoundError(f"Missing checkpoint: {ckpt}")
        model = build_model("resnet34_random").to(device)
        sd = torch.load(ckpt, map_location=device, weights_only=True)
        model.load_state_dict(sd, strict=True)
        model.eval()
        models[seed] = model
    return models


def _warp_sample(
    img_rgb: np.ndarray,
    mask_u8: np.ndarray,
    k: float,
) -> Tuple[np.ndarray, np.ndarray, bool]:
    h, w = mask_u8.shape
    ys, xs = np.nonzero(mask_u8 > 0)
    cx, cy = float(xs.mean()), float(ys.mean())
    xmin, xmax = int(xs.min()), int(xs.max())
    ymin, ymax = int(ys.min()), int(ys.max())
    clipped = False
    if k > 1.0:
        clipped = (
            cx + k * (xmin - cx) < 0.0
            or cx + k * (xmax - cx) > float(w - 1)
            or cy + k * (ymin - cy) < 0.0
            or cy + k * (ymax - cy) > float(h - 1)
        )
    if abs(k - 1.0) < 1e-9:
        return img_rgb, mask_u8, False

    mat = np.array([[k, 0.0, (1.0 - k) * cx], [0.0, k, (1.0 - k) * cy]], dtype=np.float32)
    warped_img = cv2.warpAffine(
        img_rgb, mat, (w, h), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT_101
    )
    warped_mask = cv2.warpAffine(
        mask_u8, mat, (w, h), flags=cv2.INTER_NEAREST, borderMode=cv2.BORDER_CONSTANT, borderValue=0
    )
    return warped_img, warped_mask, clipped


def _render_overlay_figure(
    out_path: Path,
    img_rgb: np.ndarray,
    gt_256: np.ndarray,
    pred_256: np.ndarray,
    image_id: str,
    dice: float,
    gt_pct: float,
    ai_pct: float,
) -> None:
    h, w = img_rgb.shape[:2]
    gt_full = cv2.resize((gt_256 > 0).astype(np.uint8) * 255, (w, h), interpolation=cv2.INTER_NEAREST)
    pr_full = cv2.resize((pred_256 > 0).astype(np.uint8) * 255, (w, h), interpolation=cv2.INTER_NEAREST)
    thick = max(2, round(max(w, h) / 260))

    gt_vis = img_rgb.copy()
    gt_cnts, _ = cv2.findContours(gt_full, cv2.RETR_LIST, cv2.CHAIN_APPROX_SIMPLE)
    cv2.drawContours(gt_vis, gt_cnts, -1, (0, 230, 60), thick)

    pr_vis = img_rgb.copy()
    pr_cnts, _ = cv2.findContours(pr_full, cv2.RETR_LIST, cv2.CHAIN_APPROX_SIMPLE)
    cv2.drawContours(pr_vis, pr_cnts, -1, (240, 35, 35), thick)

    fig, axes = plt.subplots(1, 3, figsize=(13.5, 4.8), dpi=150)
    panels = [
        (img_rgb, "Foto Asli"),
        (gt_vis, "Kontur GT (Hijau)"),
        (pr_vis, "Kontur Prediksi AI (Merah)"),
    ]
    for ax, (panel, title) in zip(axes, panels):
        ax.imshow(panel)
        ax.set_title(title, fontsize=11)
        ax.axis("off")

    fig.suptitle(
        f"{image_id} | Dice = {dice:.4f} | Luas GT = {gt_pct:.2f}% | Luas AI = {ai_pct:.2f}%",
        fontsize=12.5,
        fontweight="bold",
        y=0.98,
    )
    plt.tight_layout(rect=[0, 0, 1, 0.93])
    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_path, bbox_inches="tight")
    plt.close(fig)


def run_sk2c(dataset_dir: Path, exp_dir: Path) -> None:
    _, _, test_samples, _ = load_split_samples(
        dataset_dir=dataset_dir, split="v2", split_file=DEFAULT_SPLIT_V2
    )
    test_samples = sorted(
        test_samples, key=lambda r: (_patient_num(r["patient_id"]), _visit_num(r["time_point"]))
    )
    assert len(test_samples) == 27

    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    models = _load_seed_models(exp_dir, device)
    preprocessor = WoundPreprocessor(image_size=256, normalization="zero_one")
    eval_pac_batch = _build_pac_evaluator()

    orig_cache: Dict[str, Tuple[np.ndarray, np.ndarray]] = {}
    for s in test_samples:
        img_rgb = np.array(Image.open(s["image_path"]).convert("RGB"))
        mask_u8 = (np.array(Image.open(s["mask_path"]).convert("L")) > 127).astype(np.uint8) * 255
        orig_cache[s["image_id"]] = (img_rgb, mask_u8)

    img_rows: List[Dict[str, Any]] = []
    k1_masks_seed2024: Dict[str, Tuple[np.ndarray, np.ndarray, float, float, float]] = {}

    for k in K_FACTORS:
        for s in test_samples:
            iid = s["image_id"]
            img_rgb, mask_u8 = orig_cache[iid]
            w_img, w_mask, clipped = _warp_sample(img_rgb, mask_u8, k)
            img_t = preprocessor.preprocess_image(Image.fromarray(w_img)).unsqueeze(0).to(device)
            mask_t = preprocessor.preprocess_mask(Image.fromarray(w_mask)).unsqueeze(0).to(device)
            gt_256 = mask_t[0, 0].cpu().numpy()
            gt_px = int(np.count_nonzero(gt_256 > 0))
            gt_pct = (gt_px / CANVAS_PX) * 100.0

            for seed in SEEDS:
                with torch.no_grad():
                    logits = models[seed](img_t)
                    pred_t = (torch.sigmoid(logits) >= THRESHOLD).float()
                seg = calculate_metrics(pred_t[0, 0], mask_t[0, 0])
                pred_256 = pred_t[0, 0].cpu().numpy()
                pred_px = int(np.count_nonzero(pred_256 > 0))
                pred_pct = (pred_px / CANVAS_PX) * 100.0
                rae = abs(pred_px - gt_px) / max(gt_px, 1)

                img_rows.append(
                    {
                        "seed": seed,
                        "k": k,
                        "patient_id": s["patient_id"],
                        "time_point": s["time_point"],
                        "image_id": iid,
                        "clipped": clipped,
                        "gt_wound_pixels": gt_px,
                        "gt_area_pct": gt_pct,
                        "pred_wound_pixels": pred_px,
                        "pred_area_pct": pred_pct,
                        "dice": seg["dice"],
                        "rae": rae,
                    }
                )
                if abs(k - 1.0) < 1e-9 and seed == PRIMARY_SEED:
                    k1_masks_seed2024[iid] = (gt_256, pred_256, seg["dice"], gt_pct, pred_pct)

    # Part B: 14 named overlays + 2 additional highest-Dice images on seed2024
    best_extra = [
        iid
        for iid, _ in sorted(
            ((iid, vals[2]) for iid, vals in k1_masks_seed2024.items() if iid not in OVERLAY_FIXED_IDS),
            key=lambda x: x[1],
            reverse=True,
        )[:2]
    ]
    overlay_ids = OVERLAY_FIXED_IDS + best_extra
    for iid in overlay_ids:
        img_rgb, _ = orig_cache[iid]
        gt_256, pred_256, dice_v, gt_pct, ai_pct = k1_masks_seed2024[iid]
        _render_overlay_figure(
            FIG_DIR / f"overlay_{iid}.png", img_rgb, gt_256, pred_256, iid, dice_v, gt_pct, ai_pct
        )
    print(f"Generated {len(overlay_ids)} overlay figures (extra top-2: {best_extra})")

    # Build lookup by (seed, k, image_id)
    by_ski = {(r["seed"], r["k"], r["image_id"]): r for r in img_rows}
    by_pat: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    for s in test_samples:
        by_pat[s["patient_id"]].append(s)

    pair_inputs: List[Dict[str, Any]] = []
    pac_query_gt: List[Tuple[float, float]] = []
    pac_query_k1: List[Tuple[float, float]] = []
    pac_query_k: List[Tuple[float, float]] = []

    for seed in SEEDS:
        for k in K_FACTORS:
            for pat in sorted(by_pat, key=_patient_num):
                visits = sorted(by_pat[pat], key=lambda v: _visit_num(v["time_point"]))
                t1_id = visits[0]["image_id"]
                base_k1 = by_ski[(seed, 1.0, t1_id)]
                for curr in visits[1:]:
                    vid = curr["image_id"]
                    curr_k1 = by_ski[(seed, 1.0, vid)]
                    curr_k = by_ski[(seed, k, vid)]
                    pair_inputs.append(
                        {
                            "seed": seed,
                            "k": k,
                            "patient_id": pat,
                            "baseline_id": t1_id,
                            "visit_id": vid,
                            "time_point": curr["time_point"],
                            "clipped": curr_k["clipped"],
                            "a0_gt_k1": base_k1["gt_area_pct"],
                            "at_gt_k1": curr_k1["gt_area_pct"],
                            "a0_ai_k1": base_k1["pred_area_pct"],
                            "at_ai_k1": curr_k1["pred_area_pct"],
                            "at_ai_k": curr_k["pred_area_pct"],
                        }
                    )
                    pac_query_gt.append((base_k1["gt_area_pct"], curr_k1["gt_area_pct"]))
                    pac_query_k1.append((base_k1["pred_area_pct"], curr_k1["pred_area_pct"]))
                    pac_query_k.append((base_k1["pred_area_pct"], curr_k["pred_area_pct"]))

    res_gt = eval_pac_batch(pac_query_gt)
    res_k1 = eval_pac_batch(pac_query_k1)
    res_k = eval_pac_batch(pac_query_k)

    pair_rows: List[Dict[str, Any]] = []
    for meta, (_, pac_gt, tr_gt), (_, pac_k1, tr_k1), (_, pac_k, tr_k) in zip(
        pair_inputs, res_gt, res_k1, res_k
    ):
        k = meta["k"]
        a0_ai, at_ai_1 = meta["a0_ai_k1"], meta["at_ai_k1"]
        a0_gt, at_gt_1 = meta["a0_gt_k1"], meta["at_gt_k1"]
        pac_semu_ai = ((a0_ai - (k**2) * at_ai_1) / a0_ai) * 100.0 if a0_ai > 0 else None
        pac_semu_gt = ((a0_gt - (k**2) * at_gt_1) / a0_gt) * 100.0 if a0_gt > 0 else None

        diff_gt = (pac_k - pac_gt) if (pac_k is not None and pac_gt is not None) else None
        diff_semu_ai = (pac_k - pac_semu_ai) if (pac_k is not None and pac_semu_ai is not None) else None
        diff_semu_gt = (pac_k - pac_semu_gt) if (pac_k is not None and pac_semu_gt is not None) else None

        pair_rows.append(
            {
                **meta,
                "low_baseline_gt": a0_gt < 1.0,
                "pac_gt_k1": pac_gt,
                "pac_ai_k1": pac_k1,
                "pac_ai_k": pac_k,
                "pac_semu_ai": pac_semu_ai,
                "pac_semu_gt": pac_semu_gt,
                "diff_vs_gt_k1_pp": diff_gt,
                "abs_diff_vs_gt_k1_pp": abs(diff_gt) if diff_gt is not None else None,
                "diff_vs_semu_ai_pp": diff_semu_ai,
                "abs_diff_vs_semu_ai_pp": abs(diff_semu_ai) if diff_semu_ai is not None else None,
                "diff_vs_semu_gt_pp": diff_semu_gt,
                "abs_diff_vs_semu_gt_pp": abs(diff_semu_gt) if diff_semu_gt is not None else None,
                "trend_gt_k1": tr_gt,
                "trend_ai_k1": tr_k1,
                "trend_ai_k": tr_k,
                "trend_changed_vs_k1": tr_k != tr_k1,
                "trend_matches_gt_k1": tr_k == tr_gt,
            }
        )

    _write_csv(OUT_DIR / "sk2c_per_image.csv", img_rows)
    _write_csv(OUT_DIR / "sk2c_per_pair.csv", pair_rows)

    summary_data = _summarize_sk2c(img_rows, pair_rows)
    _plot_dice_rae(summary_data, FIG_DIR / "sk2c_dice_rae_vs_k.png")
    _plot_pac_diff(summary_data, FIG_DIR / "sk2c_pac_diff_vs_k.png")
    _append_to_sk2_summary(OUT_DIR / "sk2_summary.md", summary_data, img_rows, overlay_ids, best_extra)
    print("SK-2c complete.")


def _write_csv(path: Path, rows: List[Dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)


def _summarize_sk2c(
    img_rows: List[Dict[str, Any]], pair_rows: List[Dict[str, Any]]
) -> Dict[float, Dict[str, Any]]:
    stats: Dict[float, Dict[str, Any]] = {}
    for k in K_FACTORS:
        img_per_seed = {}
        pair_per_seed = {}
        for seed in SEEDS:
            sub_i_all = [r for r in img_rows if r["seed"] == seed and r["k"] == k]
            sub_i = [r for r in sub_i_all if not r["clipped"]]
            img_per_seed[seed] = {
                "n_valid": len(sub_i),
                "n_excluded": len(sub_i_all) - len(sub_i),
                "mean_dice": float(np.mean([r["dice"] for r in sub_i])),
                "median_rae": float(np.median([r["rae"] for r in sub_i])),
                "mean_rae": float(np.mean([r["rae"] for r in sub_i])),
            }

            sub_p_all = [r for r in pair_rows if r["seed"] == seed and r["k"] == k]
            sub_p = [r for r in sub_p_all if not r["clipped"]]
            sub_p_ge1 = [r for r in sub_p if not r["low_baseline_gt"]]
            pair_per_seed[seed] = {
                "n_valid": len(sub_p),
                "n_excluded": len(sub_p_all) - len(sub_p),
                "med_abs_diff_gt": float(np.median([r["abs_diff_vs_gt_k1_pp"] for r in sub_p])),
                "mean_abs_diff_gt": float(np.mean([r["abs_diff_vs_gt_k1_pp"] for r in sub_p])),
                "med_abs_diff_semu_ai": float(np.median([r["abs_diff_vs_semu_ai_pp"] for r in sub_p])),
                "med_abs_diff_semu_gt": float(np.median([r["abs_diff_vs_semu_gt_pp"] for r in sub_p])),
                "n_changed": sum(1 for r in sub_p if r["trend_changed_vs_k1"]),
                "med_abs_diff_gt_ge1": float(np.median([r["abs_diff_vs_gt_k1_pp"] for r in sub_p_ge1])),
                "med_abs_diff_semu_ai_ge1": float(np.median([r["abs_diff_vs_semu_ai_pp"] for r in sub_p_ge1])),
                "n_changed_ge1": sum(1 for r in sub_p_ge1 if r["trend_changed_vs_k1"]),
                "n_valid_ge1": len(sub_p_ge1),
            }
        stats[k] = {"img": img_per_seed, "pair": pair_per_seed}
    return stats


def _plot_dice_rae(stats: Dict[float, Dict[str, Any]], out_path: Path) -> None:
    ks = K_FACTORS
    dice_24 = [stats[k]["img"][PRIMARY_SEED]["mean_dice"] for k in ks]
    rae_24 = [stats[k]["img"][PRIMARY_SEED]["median_rae"] for k in ks]
    dice_mean = [np.mean([stats[k]["img"][s]["mean_dice"] for s in SEEDS]) for k in ks]
    dice_sd = [np.std([stats[k]["img"][s]["mean_dice"] for s in SEEDS], ddof=1) for k in ks]
    rae_mean = [np.mean([stats[k]["img"][s]["median_rae"] for s in SEEDS]) for k in ks]
    rae_sd = [np.std([stats[k]["img"][s]["median_rae"] for s in SEEDS], ddof=1) for k in ks]

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11, 4.3), dpi=150)
    ax1.errorbar(ks, dice_mean, yerr=dice_sd, fmt="o-", capsize=4, label="3-Seed Mean ± SD")
    ax1.plot(ks, dice_24, "s--", label="seed2024")
    ax1.axvline(1.0, color="gray", linestyle=":", linewidth=1)
    ax1.set_xlabel("Faktor Skala Linear (k)")
    ax1.set_ylabel("Mean Dice")
    ax1.set_title("Sensitivitas Dice terhadap Skala Foto")
    ax1.grid(alpha=0.3)
    ax1.legend()

    ax2.errorbar(ks, rae_mean, yerr=rae_sd, fmt="o-", capsize=4, color="#d95f02", label="3-Seed Mean ± SD")
    ax2.plot(ks, rae_24, "s--", color="#7570b3", label="seed2024")
    ax2.axvline(1.0, color="gray", linestyle=":", linewidth=1)
    ax2.set_xlabel("Faktor Skala Linear (k)")
    ax2.set_ylabel("Median RAE")
    ax2.set_title("Sensitivitas RAE terhadap Skala Foto")
    ax2.grid(alpha=0.3)
    ax2.legend()

    plt.tight_layout()
    fig.savefig(out_path, bbox_inches="tight")
    plt.close(fig)


def _plot_pac_diff(stats: Dict[float, Dict[str, Any]], out_path: Path) -> None:
    ks = K_FACTORS
    d_gt_24 = [stats[k]["pair"][PRIMARY_SEED]["med_abs_diff_gt"] for k in ks]
    d_semu_24 = [stats[k]["pair"][PRIMARY_SEED]["med_abs_diff_semu_ai"] for k in ks]
    chg_24 = [stats[k]["pair"][PRIMARY_SEED]["n_changed"] for k in ks]
    chg_mean = [np.mean([stats[k]["pair"][s]["n_changed"] for s in SEEDS]) for k in ks]
    chg_sd = [np.std([stats[k]["pair"][s]["n_changed"] for s in SEEDS], ddof=1) for k in ks]

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11, 4.3), dpi=150)
    ax1.plot(ks, d_gt_24, "o-", label="|PAC_AI(k) - PAC_GT(1)| (s2024)")
    ax1.plot(ks, d_semu_24, "s--", label="|PAC_AI(k) - PAC_semu_AI(k)| (s2024)")
    ax1.axvline(1.0, color="gray", linestyle=":", linewidth=1)
    ax1.set_xlabel("Faktor Skala Linear (k)")
    ax1.set_ylabel("Median |Selisih PAC| (pp)")
    ax1.set_title("Deviasi PAC vs Skala Tindak Lanjut (k)")
    ax1.grid(alpha=0.3)
    ax1.legend()

    ax2.errorbar(ks, chg_mean, yerr=chg_sd, fmt="o-", capsize=4, label="3-Seed Mean ± SD")
    ax2.plot(ks, chg_24, "s--", label="seed2024")
    ax2.axvline(1.0, color="gray", linestyle=":", linewidth=1)
    ax2.set_xlabel("Faktor Skala Linear (k)")
    ax2.set_ylabel("Jumlah Pasangan Berubah Status Tren")
    ax2.set_title("Perubahan Status Tren vs Baseline k=1.0")
    ax2.grid(alpha=0.3)
    ax2.legend()

    plt.tight_layout()
    fig.savefig(out_path, bbox_inches="tight")
    plt.close(fig)


def _append_to_sk2_summary(
    md_path: Path,
    stats: Dict[float, Dict[str, Any]],
    img_rows: List[Dict[str, Any]],
    overlay_ids: List[str],
    best_extra: List[str],
) -> None:
    existing = md_path.read_text(encoding="utf-8")
    head = existing.split("\n## SK-2c")[0].rstrip()

    clipped_imgs = defaultdict(list)
    for r in img_rows:
        if r["seed"] == PRIMARY_SEED and r["clipped"]:
            clipped_imgs[r["k"]].append(r["image_id"])

    lines = [
        head,
        "",
        "---",
        "",
        "## SK-2c — Sensitivitas Skala Foto (`k ∈ {0.7..1.3}`)",
        "",
        "- Metode transformasi: affine skala terpusat centroid masker GT pada resolusi asli (`cv2.INTER_LINEAR` + `cv2.BORDER_REFLECT_101` untuk citra saat `k < 1` dan `k != 1`; `cv2.INTER_NEAREST` + nol padding untuk masker), lalu `resize 256×256`, `x/255.0`, threshold `>= 0.5`.",
        f"- Figur overlay kualitatif (`seed2024`, 16 citra): 14 citra wajib + 2 Dice tertinggi ({', '.join(best_extra)}) disimpan di `ml/experiments/sk2/figures/`.",
        "- Citra dengan masker GT terpotong tepi pada `k > 1` (dikeluarkan dari statistik utama): "
        + "; ".join(f"`k={k}`: n={len(clipped_imgs[k])} ({', '.join(clipped_imgs[k]) or '-'})" for k in K_FACTORS if k > 1.0)
        + ".",
        "",
        "### Tabel C1 — Segmentasi per `k` (Luka Terpotong Dikeluarkan)",
        "",
        "| k | n_valid (keluar) | Dice s2024 | Median RAE s2024 | Dice (3-seed) | Median RAE (3-seed) | Mean RAE (3-seed) |",
        "|--:|:----------------:|-----------:|-----------------:|--------------:|--------------------:|------------------:|",
    ]
    for k in K_FACTORS:
        i24 = stats[k]["img"][PRIMARY_SEED]
        ps = [stats[k]["img"][s] for s in SEEDS]
        lines.append(
            f"| {k:.1f} | {i24['n_valid']} ({i24['n_excluded']}) | {i24['mean_dice']:.4f} | {i24['median_rae']:.4f} | "
            f"{_fmt_ms([x['mean_dice'] for x in ps])} | {_fmt_ms([x['median_rae'] for x in ps])} | {_fmt_ms([x['mean_rae'] for x in ps])} |"
        )

    lines.extend(
        [
            "",
            "### Tabel C2 — Efek Skala ke PAC (`T1` Tetap `k=1`, Hanya `T2..Tn` Diskala; Terpotong Dikeluarkan)",
            "",
            "| k | n_pair (keluar) | Med \\|ΔPAC vs GT(1)\\| s2024 | Med \\|ΔPAC vs semu_AI\\| s2024 | Med \\|ΔPAC vs semu_GT\\| s2024 | Berubah Tren s2024 | Med \\|ΔPAC vs GT(1)\\| (3-seed) | Berubah Tren (3-seed) |",
            "|--:|:---------------:|----------------------------:|-----------------------------:|-----------------------------:|-------------------:|-------------------------------:|----------------------:|",
        ]
    )
    for k in K_FACTORS:
        p24 = stats[k]["pair"][PRIMARY_SEED]
        ps = [stats[k]["pair"][s] for s in SEEDS]
        lines.append(
            f"| {k:.1f} | {p24['n_valid']} ({p24['n_excluded']}) | {p24['med_abs_diff_gt']:.2f} pp | "
            f"{p24['med_abs_diff_semu_ai']:.2f} pp | {p24['med_abs_diff_semu_gt']:.2f} pp | "
            f"{p24['n_changed']}/{p24['n_valid']} | {_fmt_ms([x['med_abs_diff_gt'] for x in ps], 2)} pp | "
            f"{_fmt_ms([x['n_changed'] for x in ps], 2)}/{p24['n_valid']} |"
        )

    lines.extend(
        [
            "",
            "### Tabel C3 — Subset `A0_GT >= 1%` pada SK-2c",
            "",
            "| k | n_pair | Med \\|ΔPAC vs GT(1)\\| s2024 | Med \\|ΔPAC vs semu_AI\\| s2024 | Berubah Tren s2024 | Med \\|ΔPAC vs GT(1)\\| (3-seed) | Berubah Tren (3-seed) |",
            "|--:|-------:|----------------------------:|-----------------------------:|-------------------:|-------------------------------:|----------------------:|",
        ]
    )
    for k in K_FACTORS:
        p24 = stats[k]["pair"][PRIMARY_SEED]
        ps = [stats[k]["pair"][s] for s in SEEDS]
        lines.append(
            f"| {k:.1f} | {p24['n_valid_ge1']} | {p24['med_abs_diff_gt_ge1']:.2f} pp | "
            f"{p24['med_abs_diff_semu_ai_ge1']:.2f} pp | {p24['n_changed_ge1']}/{p24['n_valid_ge1']} | "
            f"{_fmt_ms([x['med_abs_diff_gt_ge1'] for x in ps], 2)} pp | {_fmt_ms([x['n_changed_ge1'] for x in ps], 2)}/{p24['n_valid_ge1']} |"
        )

    md_path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate SK-2 qualitative overlays and SK-2c scale sensitivity.")
    parser.add_argument("--dataset-dir", type=Path, default=DEFAULT_DATASET_DIR)
    parser.add_argument("--exp-dir", type=Path, default=DEFAULT_EXP_DIR)
    args = parser.parse_args()
    run_sk2c(args.dataset_dir, args.exp_dir)


if __name__ == "__main__":
    main()
