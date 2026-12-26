"""Full SK-2a, SK-2b, SK-2c, and SK-2d evaluation on production ResNeXt50-UNet seed123.

Designed to run inside the `test-backend` Docker container using only stdlib, numpy,
PIL, PyTorch, and production `app.services.{segmentation,pac,calibration}` modules.
"""

from __future__ import annotations

from collections import defaultdict
import csv
import io
import json
import math
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import numpy as np
from PIL import Image, ImageOps

from app.services.calibration import (
    CalibrationValidationError,
    compute_and_validate_calibration,
)
from app.services.pac import (
    calculate_relative_area,
    evaluate_pac_and_trend,
    evaluate_visit_longitudinal,
)
from app.services.segmentation import (
    CANONICAL_MASK_SIZE,
    get_model_identity,
    load_segmentation_model,
    run_model_segmentation,
)

DATASET_ROOT = Path("/lutseg_dataset")
SPLIT_V2_PATH = Path("/app/ml/data/splits/split_v2.json")
BENCH_PER_IMAGE = Path("/bench_v2/reports/benchmark_per_image.csv")
OUT_DIR = Path("/work_sk2")
CALIB_CSV = OUT_DIR / "sk2d_calibration_points.csv"

ARCH_NAME = "resnext50_unet"
PRIMARY_SEED = 123
SEEDS = [42, 123, 2024]
K_FACTORS = [0.7, 0.8, 0.9, 1.0, 1.1, 1.2, 1.3]
SIM_K_FACTORS = [0.8, 0.9, 1.1, 1.2]
JITTER_SIGMAS = (1.0, 2.0)
N_JITTER = 1000
CANVAS_PX = float(CANONICAL_MASK_SIZE * CANONICAL_MASK_SIZE)  # 65536.0
BADGES = ["menurun", "stabil", "meningkat"]
SIZE_GROUPS = ["Semua", "<2%", "2-20%", ">20%"]


def _patient_num(pid: str) -> int:
    return int(pid.split("_")[1])


def _visit_num(tp: str) -> int:
    return int(tp[1:])


def _size_group(area_pct: float) -> str:
    if area_pct < 2.0:
        return "<2%"
    if area_pct <= 20.0:
        return "2-20%"
    return ">20%"


def _fmt_ms(vals: list[float], digits: int = 4) -> str:
    arr = np.asarray(vals, dtype=np.float64)
    sd = float(np.std(arr, ddof=1)) if len(arr) > 1 else 0.0
    return f"{float(np.mean(arr)):.{digits}f} ± {sd:.{digits}f}"


def _pearson(x: list[float], y: list[float]) -> float:
    ax = np.asarray(x, dtype=np.float64)
    ay = np.asarray(y, dtype=np.float64)
    if len(ax) < 2 or np.std(ax) == 0.0 or np.std(ay) == 0.0:
        return float("nan")
    return float(np.corrcoef(ax, ay)[0, 1])


def _discover_test_assets() -> list[dict[str, Any]]:
    manifest = json.loads(SPLIT_V2_PATH.read_text(encoding="utf-8"))
    test_ids: list[str] = manifest["test"]["images"]

    img_root = DATASET_ROOT / "Images"
    mask_root = DATASET_ROOT / "Wound_Masks"
    if not mask_root.is_dir():
        mask_root = DATASET_ROOT / "Masks"

    img_by_stem = {
        p.stem: p
        for p in img_root.rglob("*")
        if p.is_file() and p.suffix.lower() in {".jpg", ".jpeg", ".png"}
    }
    mask_by_stem = {
        p.stem: p
        for p in mask_root.rglob("*")
        if p.is_file() and p.suffix.lower() in {".png", ".jpg", ".jpeg"}
    }

    samples: list[dict[str, Any]] = []
    for image_id in test_ids:
        num = image_id.split("T_")[0].lstrip("P")
        tp = "T" + image_id.split("T_")[1]
        pid = f"Patient_{num}"
        if image_id not in img_by_stem or image_id not in mask_by_stem:
            raise FileNotFoundError(f"Asset hilang untuk {image_id}")
        samples.append(
            {
                "image_id": image_id,
                "patient_id": pid,
                "time_point": tp,
                "image_path": img_by_stem[image_id],
                "mask_path": mask_by_stem[image_id],
            }
        )
    samples.sort(key=lambda s: (_patient_num(s["patient_id"]), _visit_num(s["time_point"])))
    return samples


def _load_rgb_and_mask(sample: dict[str, Any]) -> tuple[np.ndarray, np.ndarray]:
    with Image.open(sample["image_path"]) as im:
        im = ImageOps.exif_transpose(im).convert("RGB")
        rgb = np.asarray(im, dtype=np.uint8)
    with Image.open(sample["mask_path"]) as mk:
        mk = ImageOps.exif_transpose(mk).convert("L")
        if mk.size != (rgb.shape[1], rgb.shape[0]):
            mk = mk.resize((rgb.shape[1], rgb.shape[0]), Image.Resampling.NEAREST)
        mask = (np.asarray(mk, dtype=np.uint8) > 127).astype(np.uint8)
    return rgb, mask


def _canonical_mask(mask: np.ndarray) -> np.ndarray:
    im = Image.fromarray((mask * 255).astype(np.uint8), mode="L")
    im = im.resize((CANONICAL_MASK_SIZE, CANONICAL_MASK_SIZE), Image.Resampling.NEAREST)
    return (np.asarray(im, dtype=np.uint8) > 127).astype(np.uint8)


def _encode_png_bytes(rgb: np.ndarray) -> bytes:
    buf = io.BytesIO()
    Image.fromarray(rgb, mode="RGB").save(buf, format="PNG")
    return buf.getvalue()


def _decode_mask_png(png_bytes: bytes) -> np.ndarray:
    with Image.open(io.BytesIO(png_bytes)) as im:
        arr = np.asarray(im.convert("L"), dtype=np.uint8)
    return (arr > 127).astype(np.uint8)


def _dice(pred: np.ndarray, gt: np.ndarray, eps: float = 1e-5) -> float:
    tp = float(np.sum((pred == 1) & (gt == 1)))
    fp = float(np.sum((pred == 1) & (gt == 0)))
    fn = float(np.sum((pred == 0) & (gt == 1)))
    return (2.0 * tp + eps) / (2.0 * tp + fp + fn + eps)


def _iou(pred: np.ndarray, gt: np.ndarray, eps: float = 1e-5) -> float:
    tp = float(np.sum((pred == 1) & (gt == 1)))
    fp = float(np.sum((pred == 1) & (gt == 0)))
    fn = float(np.sum((pred == 0) & (gt == 1)))
    return (tp + eps) / (tp + fp + fn + eps)


def _mask_centroid(mask: np.ndarray) -> tuple[float, float]:
    ys, xs = np.nonzero(mask > 0)
    if len(xs) == 0:
        return mask.shape[1] / 2.0, mask.shape[0] / 2.0
    return float(np.mean(xs)), float(np.mean(ys))


def _warp_sample_pil(
    rgb: np.ndarray, mask: np.ndarray, k: float
) -> tuple[np.ndarray, np.ndarray, bool, tuple[float, float]]:
    """Centroid-centered linear scale warp with reflection padding (k<1) and clipping check (k>1).

    Returns (warped_rgb, warped_mask, is_clipped, (cx, cy)).
    """
    h, w = rgb.shape[:2]
    cx, cy = _mask_centroid(mask)
    if abs(k - 1.0) < 1e-9:
        return rgb.copy(), mask.copy(), False, (cx, cy)

    # Check whether any GT wound pixel maps outside [0, w-1] x [0, h-1]
    ys, xs = np.nonzero(mask > 0)
    is_clipped = False
    if len(xs) > 0:
        nx = cx + k * (xs - cx)
        ny = cy + k * (ys - cy)
        if np.any(nx < 0.0) or np.any(nx > w - 1.0) or np.any(ny < 0.0) or np.any(ny > h - 1.0):
            is_clipped = True

    # Inverse mapping grid: src = c + (dst - c) / k
    # Scale image to (round(w*k), round(h*k)) then place/crop at centroid alignment
    nw = max(1, int(round(w * k)))
    nh = max(1, int(round(h * k)))
    scaled_rgb = np.asarray(
        Image.fromarray(rgb, mode="RGB").resize((nw, nh), Image.Resampling.BILINEAR),
        dtype=np.uint8,
    )
    scaled_mask = np.asarray(
        Image.fromarray((mask * 255).astype(np.uint8), mode="L").resize(
            (nw, nh), Image.Resampling.NEAREST
        ),
        dtype=np.uint8,
    )
    scaled_mask = (scaled_mask > 127).astype(np.uint8)

    # Integer shift so center (cx*k, cy*k) aligns to (cx, cy)
    ox = int(round(cx - cx * k))
    oy = int(round(cy - cy * k))

    # Build output RGB using reflection padding when source falls outside scaled image
    pad_l = max(0, ox)
    pad_t = max(0, oy)
    pad_r = max(0, w - (ox + nw))
    pad_b = max(0, h - (oy + nh))

    if pad_l > 0 or pad_t > 0 or pad_r > 0 or pad_b > 0:
        # Clamp reflection pad width to dim-1
        eff_rgb = np.pad(
            scaled_rgb,
            ((pad_t, pad_b), (pad_l, pad_r), (0, 0)),
            mode="reflect" if (min(nh, nw) > max(pad_t, pad_b, pad_l, pad_r)) else "edge",
        )
        eff_mask = np.pad(
            scaled_mask,
            ((pad_t, pad_b), (pad_l, pad_r)),
            mode="constant",
            constant_values=0,
        )
        sx0 = pad_l - ox
        sy0 = pad_t - oy
    else:
        eff_rgb = scaled_rgb
        eff_mask = scaled_mask
        sx0 = -ox
        sy0 = -oy

    out_rgb = eff_rgb[sy0 : sy0 + h, sx0 : sx0 + w].copy()
    out_mask = eff_mask[sy0 : sy0 + h, sx0 : sx0 + w].copy()
    return out_rgb, out_mask, is_clipped, (cx, cy)


def _write_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    if not rows:
        return
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)


def _load_3seed_bench() -> dict[int, dict[str, dict[str, Any]]]:
    """Load 3-seed TTA ResNeXt50-UNet metrics from benchmark_v2_512/reports/benchmark_per_image.csv."""
    by_seed: dict[int, dict[str, dict[str, Any]]] = defaultdict(dict)
    with BENCH_PER_IMAGE.open("r", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if r["arch"] != ARCH_NAME or r["mode"] != "tta":
                continue
            seed = int(r["seed"])
            gt_px = int(r["gt_px"])
            pred_px = int(r["pred_px"])
            # 512x512 native pixels -> relative area %
            total_512 = 512.0 * 512.0
            a_gt = (gt_px / total_512) * 100.0
            a_pred = (pred_px / total_512) * 100.0
            by_seed[seed][r["id"]] = {
                "gt_px": gt_px,
                "pred_px": pred_px,
                "a_gt": a_gt,
                "a_pred": a_pred,
                "dice": float(r["dice"]),
                "iou": float(r["iou"]),
                "rae": float(r["rae"]),
                "sre": float(r["sre"]),
            }
    return by_seed


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    print("Loading production segmentation model...")
    load_segmentation_model(require_exists=True)
    ident = get_model_identity()
    print("MODEL_IDENTITY:", json.dumps(ident))

    samples = _discover_test_assets()
    assert len(samples) == 27, f"Expected 27 test images, got {len(samples)}"
    bench_3seed = _load_3seed_bench()

    # Cache original RGB/masks and run production inference at k=1.0
    orig_cache: dict[str, tuple[np.ndarray, np.ndarray, np.ndarray]] = {}
    prod_k1: dict[str, dict[str, Any]] = {}
    print("\n=== SK-2a: Running production ResNeXt50-UNet seed123 on 27 test images ===")
    for s in samples:
        iid = s["image_id"]
        rgb, gt_orig = _load_rgb_and_mask(s)
        gt_256 = _canonical_mask(gt_orig)
        orig_cache[iid] = (rgb, gt_orig, gt_256)
        n_pred, mask_png = run_model_segmentation(s["image_path"].read_bytes())
        pred_256 = _decode_mask_png(mask_png)
        n_gt = int(np.sum(gt_256))
        a_gt = calculate_relative_area(n_gt)
        a_pred = calculate_relative_area(n_pred)
        prod_k1[iid] = {
            "patient_id": s["patient_id"],
            "time_point": s["time_point"],
            "image_id": iid,
            "size_group": _size_group(a_gt),
            "gt_px": n_gt,
            "pred_px": n_pred,
            "a_gt": a_gt,
            "a_pred": a_pred,
            "dice": _dice(pred_256, gt_256),
            "iou": _iou(pred_256, gt_256),
            "rae": abs(a_pred - a_gt) / a_gt,
            "sre": (a_pred - a_gt) / a_gt,
            "diff_pp": a_pred - a_gt,
            "pred_256": pred_256,
        }

    # Save SK-2a per-image CSV
    sk2a_rows: list[dict[str, Any]] = []
    for s in samples:
        iid = s["image_id"]
        p1 = prod_k1[iid]
        s_preds = [bench_3seed[sd][iid]["a_pred"] for sd in SEEDS]
        sk2a_rows.append(
            {
                "patient_id": p1["patient_id"],
                "time_point": p1["time_point"],
                "image_id": iid,
                "size_group": p1["size_group"],
                "gt_px_256": p1["gt_px"],
                "pred_px_256": p1["pred_px"],
                "a_gt_pct": round(p1["a_gt"], 4),
                "prod_seed123_a_pred_pct": round(p1["a_pred"], 4),
                "prod_seed123_dice": round(p1["dice"], 4),
                "prod_seed123_iou": round(p1["iou"], 4),
                "prod_seed123_rae": round(p1["rae"], 4),
                "prod_seed123_sre": round(p1["sre"], 4),
                "prod_seed123_diff_pp": round(p1["diff_pp"], 4),
                "b512_seed42_a_pred_pct": round(bench_3seed[42][iid]["a_pred"], 4),
                "b512_seed123_a_pred_pct": round(bench_3seed[123][iid]["a_pred"], 4),
                "b512_seed2024_a_pred_pct": round(bench_3seed[2024][iid]["a_pred"], 4),
                "b512_mean_a_pred_pct": round(float(np.mean(s_preds)), 4),
                "b512_sd_a_pred_pct": round(float(np.std(s_preds, ddof=1)), 4),
            }
        )
    _write_csv(OUT_DIR / "sk2a_per_image.csv", sk2a_rows)

    # Build SK-2a group stats (production seed123 + 3-seed benchmark 512 TTA)
    sk2a_prod_stats: dict[str, dict[str, Any]] = {}
    sk2a_3seed_stats: dict[str, dict[str, Any]] = {}
    for grp in SIZE_GROUPS:
        sub = [prod_k1[s["image_id"]] for s in samples if grp == "Semua" or prod_k1[s["image_id"]]["size_group"] == grp]
        sk2a_prod_stats[grp] = {
            "n": len(sub),
            "med_rae": float(np.median([x["rae"] for x in sub])),
            "mean_rae": float(np.mean([x["rae"] for x in sub])),
            "bias_sre": float(np.mean([x["sre"] for x in sub])),
            "bias_pp": float(np.mean([x["diff_pp"] for x in sub])),
            "mae_pp": float(np.mean([abs(x["diff_pp"]) for x in sub])),
            "pearson_r": _pearson([x["a_gt"] for x in sub], [x["a_pred"] for x in sub]),
        }
        med_raes, mean_raes, bias_sres, bias_pps, mae_pps, prs = [], [], [], [], [], []
        for sd in SEEDS:
            ssub = [bench_3seed[sd][s["image_id"]] for s in samples if grp == "Semua" or prod_k1[s["image_id"]]["size_group"] == grp]
            raes = [x["rae"] for x in ssub]
            sres = [x["sre"] for x in ssub]
            dpps = [x["a_pred"] - x["a_gt"] for x in ssub]
            med_raes.append(float(np.median(raes)))
            mean_raes.append(float(np.mean(raes)))
            bias_sres.append(float(np.mean(sres)))
            bias_pps.append(float(np.mean(dpps)))
            mae_pps.append(float(np.mean([abs(v) for v in dpps])))
            prs.append(_pearson([x["a_gt"] for x in ssub], [x["a_pred"] for x in ssub]))
        sk2a_3seed_stats[grp] = {
            "n": len(sub),
            "med_rae": _fmt_ms(med_raes),
            "mean_rae": _fmt_ms(mean_raes),
            "bias_sre": _fmt_ms(bias_sres),
            "bias_pp": _fmt_ms(bias_pps),
            "mae_pp": _fmt_ms(mae_pps),
            "pearson_r": _fmt_ms(prs),
        }

    # === SK-2b: 19 longitudinal pairs ===
    print("=== SK-2b: Computing longitudinal PAC & trend agreement (19 pairs) ===")
    by_patient: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for s in samples:
        by_patient[s["patient_id"]].append(s)

    pairs: list[tuple[str, str, str]] = []
    for pid in sorted(by_patient, key=_patient_num):
        lst = sorted(by_patient[pid], key=lambda x: _visit_num(x["time_point"]))
        base = lst[0]["image_id"]
        for v in lst[1:]:
            pairs.append((pid, base, v["image_id"]))
    assert len(pairs) == 19, f"Expected 19 pairs, got {len(pairs)}"

    sk2b_rows: list[dict[str, Any]] = []
    cm_prod = {b1: {b2: 0 for b2 in BADGES} for b1 in BADGES}
    cm_3s = {b1: {b2: 0 for b2 in BADGES} for b1 in BADGES}
    mismatches_prod: list[dict[str, Any]] = []
    per_seed_sk2b: dict[int, dict[str, Any]] = {}

    for pid, base_id, vis_id in pairs:
        a0_gt, at_gt = prod_k1[base_id]["a_gt"], prod_k1[vis_id]["a_gt"]
        a0_ai, at_ai = prod_k1[base_id]["a_pred"], prod_k1[vis_id]["a_pred"]
        _, pac_gt, badge_gt, _ = evaluate_pac_and_trend(a0_gt, at_gt)
        _, pac_ai, badge_ai, _ = evaluate_pac_and_trend(a0_ai, at_ai)
        dpac = (pac_ai - pac_gt) if (pac_ai is not None and pac_gt is not None) else 0.0
        match = badge_gt == badge_ai
        cm_prod[badge_gt][badge_ai] += 1
        row_b = {
            "patient_id": pid,
            "pair_id": f"{base_id}->{vis_id}",
            "a0_gt_pct": round(a0_gt, 4),
            "at_gt_pct": round(at_gt, 4),
            "a0_ai_pct": round(a0_ai, 4),
            "at_ai_pct": round(at_ai, 4),
            "pac_gt_pct": round(pac_gt or 0.0, 4),
            "pac_ai_pct": round(pac_ai or 0.0, 4),
            "delta_pac_pp": round(dpac, 4),
            "abs_delta_pac_pp": round(abs(dpac), 4),
            "badge_gt": badge_gt,
            "badge_ai": badge_ai,
            "match": match,
            "low_baseline": a0_gt < 1.0,
        }
        sk2b_rows.append(row_b)
        if not match:
            mismatches_prod.append(row_b)

    _write_csv(OUT_DIR / "sk2b_per_pair.csv", sk2b_rows)

    for sd in SEEDS:
        abs_dpacs = []
        matches = 0
        sub_ge1_dp, sub_ge1_m = [], 0
        sub_lt1_dp, sub_lt1_m = [], 0
        for pid, base_id, vis_id in pairs:
            a0_gt, at_gt = bench_3seed[sd][base_id]["a_gt"], bench_3seed[sd][vis_id]["a_gt"]
            a0_ai, at_ai = bench_3seed[sd][base_id]["a_pred"], bench_3seed[sd][vis_id]["a_pred"]
            _, p_gt, b_gt, _ = evaluate_pac_and_trend(a0_gt, at_gt)
            _, p_ai, b_ai, _ = evaluate_pac_and_trend(a0_ai, at_ai)
            adp = abs((p_ai or 0.0) - (p_gt or 0.0))
            m = 1 if b_gt == b_ai else 0
            cm_3s[b_gt][b_ai] += 1
            abs_dpacs.append(adp)
            matches += m
            if a0_gt >= 1.0:
                sub_ge1_dp.append(adp)
                sub_ge1_m += m
            else:
                sub_lt1_dp.append(adp)
                sub_lt1_m += m
        per_seed_sk2b[sd] = {
            "med_dpac": float(np.median(abs_dpacs)),
            "mean_dpac": float(np.mean(abs_dpacs)),
            "match": matches,
            "ge1_med": float(np.median(sub_ge1_dp)),
            "ge1_mean": float(np.mean(sub_ge1_dp)),
            "ge1_match": sub_ge1_m,
            "lt1_med": float(np.median(sub_lt1_dp)),
            "lt1_mean": float(np.mean(sub_lt1_dp)),
            "lt1_match": sub_lt1_m,
        }

    # === SK-2c: Scale sensitivity k in {0.7..1.3} (27 * 7 = 189 inferences) ===
    print("=== SK-2c: Running photo scale sensitivity (27 x 7 = 189 inferences) ===")
    sk2c_img_rows: list[dict[str, Any]] = []
    sk2c_by_k: dict[float, dict[str, dict[str, Any]]] = {k: {} for k in K_FACTORS}
    for k in K_FACTORS:
        for s in samples:
            iid = s["image_id"]
            if abs(k - 1.0) < 1e-9:
                p = prod_k1[iid]
                entry = {
                    "k": k,
                    "image_id": iid,
                    "patient_id": s["patient_id"],
                    "clipped": False,
                    "a_gt": p["a_gt"],
                    "a_pred": p["a_pred"],
                    "dice": p["dice"],
                    "rae": p["rae"],
                }
            else:
                rgb, gt_orig, _ = orig_cache[iid]
                w_rgb, w_gt_orig, clipped, _ = _warp_sample_pil(rgb, gt_orig, k)
                w_gt_256 = _canonical_mask(w_gt_orig)
                n_pred, mask_png = run_model_segmentation(_encode_png_bytes(w_rgb))
                w_pred_256 = _decode_mask_png(mask_png)
                n_gt = int(np.sum(w_gt_256))
                a_gt_k = calculate_relative_area(n_gt)
                a_pred_k = calculate_relative_area(n_pred)
                rae_k = abs(a_pred_k - a_gt_k) / a_gt_k if a_gt_k > 0 else float("nan")
                entry = {
                    "k": k,
                    "image_id": iid,
                    "patient_id": s["patient_id"],
                    "clipped": clipped,
                    "a_gt": a_gt_k,
                    "a_pred": a_pred_k,
                    "dice": _dice(w_pred_256, w_gt_256),
                    "rae": rae_k,
                }
            sk2c_by_k[k][iid] = entry
            sk2c_img_rows.append(
                {
                    "k": k,
                    "patient_id": entry["patient_id"],
                    "image_id": entry["image_id"],
                    "clipped": entry["clipped"],
                    "a_gt_pct": round(entry["a_gt"], 4),
                    "a_pred_pct": round(entry["a_pred"], 4),
                    "dice": round(entry["dice"], 4),
                    "rae": round(entry["rae"], 4) if not math.isnan(entry["rae"]) else "",
                }
            )
        n_ok = sum(1 for x in sk2c_by_k[k].values() if not x["clipped"])
        d_ok = float(np.mean([x["dice"] for x in sk2c_by_k[k].values() if not x["clipped"]]))
        print(f"  k={k:.1f}: valid={n_ok}/27, mean_dice={d_ok:.4f}", flush=True)
    _write_csv(OUT_DIR / "sk2c_per_image.csv", sk2c_img_rows)

    sk2c_pair_rows: list[dict[str, Any]] = []
    sk2c_c2: list[dict[str, Any]] = []
    sk2c_c3: list[dict[str, Any]] = []
    for k in K_FACTORS:
        dp_gt1, dp_semu_ai, dp_semu_gt = [], [], []
        flips = 0
        ge1_gt1, ge1_semu_ai, ge1_flips = [], [], 0
        clipped_n = 0
        for pid, base_id, vis_id in pairs:
            if sk2c_by_k[k][vis_id]["clipped"]:
                clipped_n += 1
                continue
            a0_gt1, at_gt1 = prod_k1[base_id]["a_gt"], prod_k1[vis_id]["a_gt"]
            a0_ai1, at_ai1 = prod_k1[base_id]["a_pred"], prod_k1[vis_id]["a_pred"]
            at_aik = sk2c_by_k[k][vis_id]["a_pred"]

            _, pac_gt1, b_gt1, _ = evaluate_pac_and_trend(a0_gt1, at_gt1)
            _, pac_ai1, b_ai1, _ = evaluate_pac_and_trend(a0_ai1, at_ai1)
            _, pac_aik, b_aik, _ = evaluate_pac_and_trend(a0_ai1, at_aik)
            _, pac_semu_ai, _, _ = evaluate_pac_and_trend(a0_ai1, (k * k) * at_ai1)
            _, pac_semu_gt, _, _ = evaluate_pac_and_trend(a0_gt1, (k * k) * at_gt1)

            d_g1 = abs((pac_aik or 0.0) - (pac_gt1 or 0.0))
            d_sa = abs((pac_aik or 0.0) - (pac_semu_ai or 0.0))
            d_sg = abs((pac_aik or 0.0) - (pac_semu_gt or 0.0))
            flipped = b_aik != b_ai1
            dp_gt1.append(d_g1)
            dp_semu_ai.append(d_sa)
            dp_semu_gt.append(d_sg)
            if flipped:
                flips += 1
            if a0_gt1 >= 1.0:
                ge1_gt1.append(d_g1)
                ge1_semu_ai.append(d_sa)
                if flipped:
                    ge1_flips += 1
            sk2c_pair_rows.append(
                {
                    "k": k,
                    "patient_id": pid,
                    "pair_id": f"{base_id}->{vis_id}",
                    "pac_gt1_pct": round(pac_gt1 or 0.0, 4),
                    "pac_ai1_pct": round(pac_ai1 or 0.0, 4),
                    "pac_aik_pct": round(pac_aik or 0.0, 4),
                    "pac_semu_ai_pct": round(pac_semu_ai or 0.0, 4),
                    "pac_semu_gt_pct": round(pac_semu_gt or 0.0, 4),
                    "abs_dpac_vs_gt1": round(d_g1, 4),
                    "abs_dpac_vs_semu_ai": round(d_sa, 4),
                    "abs_dpac_vs_semu_gt": round(d_sg, 4),
                    "badge_ai1": b_ai1,
                    "badge_aik": b_aik,
                    "trend_flipped": flipped,
                    "a0_gt_ge_1": a0_gt1 >= 1.0,
                }
            )
        sk2c_c2.append(
            {
                "k": k,
                "n_valid": len(dp_gt1),
                "n_clipped": clipped_n,
                "med_gt1": float(np.median(dp_gt1)),
                "med_semu_ai": float(np.median(dp_semu_ai)),
                "med_semu_gt": float(np.median(dp_semu_gt)),
                "flips": flips,
            }
        )
        sk2c_c3.append(
            {
                "k": k,
                "n_valid": len(ge1_gt1),
                "med_gt1": float(np.median(ge1_gt1)),
                "med_semu_ai": float(np.median(ge1_semu_ai)),
                "flips": ge1_flips,
            }
        )
    _write_csv(OUT_DIR / "sk2c_per_pair.csv", sk2c_pair_rows)

    # === SK-2d: Ruler calibration + distance simulation + 1000-trial jitter ===
    print("=== SK-2d: Running ruler calibration, distance simulation, & click jitter ===")
    calib_pts: dict[str, dict[str, float]] = {}
    with CALIB_CSV.open("r", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            calib_pts[r["citra"]] = {
                "x1": float(r["x1"]),
                "y1": float(r["y1"]),
                "x2": float(r["x2"]),
                "y2": float(r["y2"]),
                "length_cm": float(r["jarak_cm"]),
            }

    cal_img_rows: list[dict[str, Any]] = []
    cal_by_id: dict[str, dict[str, Any]] = {}
    for iid in ["P15T_1", "P15T_2", "P17T_1", "P17T_2", "P18T_1", "P18T_2"]:
        rgb, gt_orig, _ = orig_cache[iid]
        h, w = rgb.shape[:2]
        p1 = prod_k1[iid]
        pt = calib_pts[iid]
        cal_ai = compute_and_validate_calibration(
            x1=pt["x1"], y1=pt["y1"], x2=pt["x2"], y2=pt["y2"],
            length_cm=pt["length_cm"], width_px=w, height_px=h,
            n_wound_px=p1["pred_px"],
        )
        cal_gt = compute_and_validate_calibration(
            x1=pt["x1"], y1=pt["y1"], x2=pt["x2"], y2=pt["y2"],
            length_cm=pt["length_cm"], width_px=w, height_px=h,
            n_wound_px=p1["gt_px"],
        )
        px_per_cm = cal_ai.delta_px / pt["length_cm"]
        entry = {
            "image_id": iid,
            "w": w,
            "h": h,
            "length_cm": pt["length_cm"],
            "delta_px": cal_ai.delta_px,
            "px_per_cm": px_per_cm,
            "scale_cm_per_px": cal_ai.scale_cm_per_px,
            "dice": p1["dice"],
            "a_gt_pct": p1["a_gt"],
            "a_ai_pct": p1["a_pred"],
            "rae_pct": p1["rae"],
            "a_gt_cm2": cal_gt.area_cm2,
            "a_ai_cm2": cal_ai.area_cm2,
            "rae_cm2": abs(cal_ai.area_cm2 - cal_gt.area_cm2) / cal_gt.area_cm2,
        }
        cal_by_id[iid] = entry
        cal_img_rows.append({k: (round(v, 4) if isinstance(v, float) else v) for k, v in entry.items()})
    _write_csv(OUT_DIR / "sk2d_per_image.csv", cal_img_rows)

    cal_pair_rows: list[dict[str, Any]] = []
    for pnum in (15, 17, 18):
        i1, i2 = f"P{pnum}T_1", f"P{pnum}T_2"
        c1, c2 = cal_by_id[i1], cal_by_id[i2]
        res_rel_gt = evaluate_visit_longitudinal(
            SimpleNamespace(area_pct=c1["a_gt_pct"], measure_mode="relative", area_cm2=None),
            SimpleNamespace(area_pct=c2["a_gt_pct"], measure_mode="relative", area_cm2=None),
        )
        res_rel_ai = evaluate_visit_longitudinal(
            SimpleNamespace(area_pct=c1["a_ai_pct"], measure_mode="relative", area_cm2=None),
            SimpleNamespace(area_pct=c2["a_ai_pct"], measure_mode="relative", area_cm2=None),
        )
        res_cm_gt = evaluate_visit_longitudinal(
            SimpleNamespace(area_pct=c1["a_gt_pct"], measure_mode="calibrated", area_cm2=c1["a_gt_cm2"]),
            SimpleNamespace(area_pct=c2["a_gt_pct"], measure_mode="calibrated", area_cm2=c2["a_gt_cm2"]),
        )
        res_cm_ai = evaluate_visit_longitudinal(
            SimpleNamespace(area_pct=c1["a_ai_pct"], measure_mode="calibrated", area_cm2=c1["a_ai_cm2"]),
            SimpleNamespace(area_pct=c2["a_ai_pct"], measure_mode="calibrated", area_cm2=c2["a_ai_cm2"]),
        )
        cal_pair_rows.append(
            {
                "patient_id": f"Patient_{pnum}",
                "pac_rel_gt": round(res_rel_gt.pac or 0.0, 2),
                "pac_rel_ai": round(res_rel_ai.pac or 0.0, 2),
                "dpac_rel_pp": round((res_rel_ai.pac or 0.0) - (res_rel_gt.pac or 0.0), 2),
                "badge_rel_gt": res_rel_gt.badge,
                "badge_rel_ai": res_rel_ai.badge,
                "match_rel": res_rel_gt.badge == res_rel_ai.badge,
                "pac_cm2_gt": round(res_cm_gt.pac or 0.0, 2),
                "pac_cm2_ai": round(res_cm_ai.pac or 0.0, 2),
                "dpac_cm2_pp": round((res_cm_ai.pac or 0.0) - (res_cm_gt.pac or 0.0), 2),
                "badge_cm2_gt": res_cm_gt.badge,
                "badge_cm2_ai": res_cm_ai.badge,
                "match_cm2": res_cm_gt.badge == res_cm_ai.badge,
            }
        )
    _write_csv(OUT_DIR / "sk2d_per_pair.csv", cal_pair_rows)

    # Distance simulation k in {0.8, 0.9, 1.1, 1.2} on T2 (ruler endpoints transformed identically)
    sim_rows: list[dict[str, Any]] = []
    for pnum in (15, 17, 18):
        i1, i2 = f"P{pnum}T_1", f"P{pnum}T_2"
        rgb2, gt2_orig, _ = orig_cache[i2]
        h2, w2 = rgb2.shape[:2]
        pt2 = calib_pts[i2]
        c1 = cal_by_id[i1]
        base_rel_ai = evaluate_visit_longitudinal(
            SimpleNamespace(area_pct=c1["a_ai_pct"], measure_mode="relative", area_cm2=None),
            SimpleNamespace(area_pct=cal_by_id[i2]["a_ai_pct"], measure_mode="relative", area_cm2=None),
        )
        base_cm_ai = evaluate_visit_longitudinal(
            SimpleNamespace(area_pct=c1["a_ai_pct"], measure_mode="calibrated", area_cm2=c1["a_ai_cm2"]),
            SimpleNamespace(area_pct=cal_by_id[i2]["a_ai_pct"], measure_mode="calibrated", area_cm2=cal_by_id[i2]["a_ai_cm2"]),
        )
        for k in SIM_K_FACTORS:
            w_rgb, w_gt, clipped, (cx, cy) = _warp_sample_pil(rgb2, gt2_orig, k)
            # Map endpoints through same centroid-centered scaling
            mx1 = cx + k * (pt2["x1"] - cx)
            my1 = cy + k * (pt2["y1"] - cy)
            mx2 = cx + k * (pt2["x2"] - cx)
            my2 = cy + k * (pt2["y2"] - cy)
            n_pred_k, _ = run_model_segmentation(_encode_png_bytes(w_rgb))
            a_pct_k = calculate_relative_area(n_pred_k)
            r_rel_k = evaluate_visit_longitudinal(
                SimpleNamespace(area_pct=c1["a_ai_pct"], measure_mode="relative", area_cm2=None),
                SimpleNamespace(area_pct=a_pct_k, measure_mode="relative", area_cm2=None),
            )
            cal_ok = True
            cm2_k = None
            pac_cm_k = None
            badge_cm_k = "invalid"
            err_msg = ""
            try:
                ck = compute_and_validate_calibration(
                    x1=mx1, y1=my1, x2=mx2, y2=my2,
                    length_cm=pt2["length_cm"], width_px=w2, height_px=h2,
                    n_wound_px=n_pred_k,
                )
                cm2_k = ck.area_cm2
                r_cm_k = evaluate_visit_longitudinal(
                    SimpleNamespace(area_pct=c1["a_ai_pct"], measure_mode="calibrated", area_cm2=c1["a_ai_cm2"]),
                    SimpleNamespace(area_pct=a_pct_k, measure_mode="calibrated", area_cm2=cm2_k),
                )
                pac_cm_k = r_cm_k.pac
                badge_cm_k = r_cm_k.badge
            except CalibrationValidationError as exc:
                cal_ok = False
                err_msg = str(exc)

            sim_rows.append(
                {
                    "patient_id": f"Patient_{pnum}",
                    "k": k,
                    "gt_clipped": clipped,
                    "cal_valid": cal_ok,
                    "err_msg": err_msg,
                    "area_pct_k": round(a_pct_k, 4),
                    "area_cm2_k": round(cm2_k, 4) if cm2_k is not None else "",
                    "pac_rel_k1": round(base_rel_ai.pac or 0.0, 2),
                    "pac_rel_k": round(r_rel_k.pac or 0.0, 2),
                    "drift_rel_pp": round(abs((r_rel_k.pac or 0.0) - (base_rel_ai.pac or 0.0)), 2),
                    "flip_rel": r_rel_k.badge != base_rel_ai.badge,
                    "pac_cm2_k1": round(base_cm_ai.pac or 0.0, 2),
                    "pac_cm2_k": round(pac_cm_k, 2) if pac_cm_k is not None else "",
                    "drift_cm2_pp": round(abs(pac_cm_k - (base_cm_ai.pac or 0.0)), 2) if pac_cm_k is not None else "",
                    "flip_cm2": (badge_cm_k != base_cm_ai.badge) if cal_ok else "",
                }
            )
    _write_csv(OUT_DIR / "sk2d_simulasi_jarak.csv", sim_rows)

    # Click jitter simulation (sigma=1, 2 px; 1000 trials; seed=123)
    rng = np.random.default_rng(123)
    jitter_rows: list[dict[str, Any]] = []
    for iid in ["P15T_1", "P15T_2", "P17T_1", "P17T_2", "P18T_1", "P18T_2"]:
        c = cal_by_id[iid]
        pt = calib_pts[iid]
        n_px = prod_k1[iid]["pred_px"]
        base_cm2 = c["a_ai_cm2"]
        for sigma in JITTER_SIGMAS:
            errs = []
            valid_n = 0
            for _ in range(N_JITTER):
                d = rng.normal(0.0, sigma, size=4)
                try:
                    rj = compute_and_validate_calibration(
                        x1=pt["x1"] + float(d[0]), y1=pt["y1"] + float(d[1]),
                        x2=pt["x2"] + float(d[2]), y2=pt["y2"] + float(d[3]),
                        length_cm=pt["length_cm"], width_px=c["w"], height_px=c["h"],
                        n_wound_px=n_px,
                    )
                    errs.append(abs(rj.area_cm2 - base_cm2) / base_cm2 * 100.0)
                    valid_n += 1
                except CalibrationValidationError:
                    pass
            jitter_rows.append(
                {
                    "image_id": iid,
                    "sigma_px": sigma,
                    "n_valid": valid_n,
                    "delta_px_base": round(c["delta_px"], 2),
                    "mean_err_cm2_pct": round(float(np.mean(errs)), 3),
                    "p95_err_cm2_pct": round(float(np.percentile(errs, 95)), 3),
                    "max_err_cm2_pct": round(float(np.max(errs)), 3),
                }
            )
    _write_csv(OUT_DIR / "sk2d_jitter.csv", jitter_rows)

    # === Write comprehensive sk2_summary.md ===
    lines: list[str] = []
    lines.append("# Ringkasan Evaluasi SK-2 (`resnext50_unet`, 512 × 512 + Horizontal-Flip TTA → 256 × 256)\n")
    lines.append(f"- **Model Produksi**: `{ident['arch']}` | Checkpoint: `{ident['checkpoint_name']}` (`{ident['checkpoint_sha256_short']}`)")
    lines.append(f"- **Konfigurasi**: `input_size={ident['input_size']}`, `use_tta={ident['use_tta']}`, `normalization={ident['normalization']}`, proyeksi *bilinear* ke `256 × 256` (`N_total = 65.536`)")
    lines.append("- **Logika Evaluasi**: Diimpor langsung dari `backend/app/services/pac.py` dan `backend/app/services/calibration.py`.\n")

    lines.append("## 1. SK-2a — Galat Pengukuran Luas Relatif (27 Citra Uji)\n")
    lines.append("### Model Produksi (`seed 123`, proyeksi 256 × 256)\n")
    lines.append("| Kelompok Luas GT | n | Median RAE | Mean RAE | Bias SRE | Bias (pp) | MAE (pp) | Pearson r |")
    lines.append("|:-----------------|--:|-----------:|---------:|---------:|----------:|---------:|----------:|")
    for grp in SIZE_GROUPS:
        st = sk2a_prod_stats[grp]
        lines.append(f"| `{grp}` | {st['n']} | {st['med_rae']:.4f} | {st['mean_rae']:.4f} | {st['bias_sre']:+.4f} | {st['bias_pp']:+.4f} | {st['mae_pp']:.4f} | {st['pearson_r']:.4f} |")

    lines.append("\n### Rata-rata ± SD Tiga Seed (`42, 123, 2024`, resolusi asli 512 × 512 TTA)\n")
    lines.append("| Kelompok Luas GT | n | Median RAE | Mean RAE | Bias SRE | Bias (pp) | MAE (pp) | Pearson r |")
    lines.append("|:-----------------|--:|-----------:|---------:|---------:|----------:|---------:|----------:|")
    for grp in SIZE_GROUPS:
        st = sk2a_3seed_stats[grp]
        lines.append(f"| `{grp}` | {st['n']} | {st['med_rae']} | {st['mean_rae']} | {st['bias_sre']} | {st['bias_pp']} | {st['mae_pp']} | {st['pearson_r']} |")

    # SK-2b section
    all_dp = [r["abs_delta_pac_pp"] for r in sk2b_rows]
    all_m = sum(1 for r in sk2b_rows if r["match"])
    ge1_dp = [r["abs_delta_pac_pp"] for r in sk2b_rows if not r["low_baseline"]]
    ge1_m = sum(1 for r in sk2b_rows if not r["low_baseline"] and r["match"])
    lt1_dp = [r["abs_delta_pac_pp"] for r in sk2b_rows if r["low_baseline"]]
    lt1_m = sum(1 for r in sk2b_rows if r["low_baseline"] and r["match"])

    lines.append("\n## 2. SK-2b — Galat PAC dan Kecocokan Status Tren (19 Pasangan Kunjungan)\n")
    lines.append("| Kelompok Pasangan | Med \\|ΔPAC\\| (s123) | Mean \\|ΔPAC\\| (s123) | Cocok Tren (s123) | Med \\|ΔPAC\\| (3-seed) | Mean \\|ΔPAC\\| (3-seed) | Cocok Tren (3-seed) |")
    lines.append("|:------------------|---------------------:|----------------------:|------------------:|-----------------------:|-----------------------:|--------------------:|")
    lines.append(
        f"| `Semua (n=19)` | {np.median(all_dp):.2f} pp | {np.mean(all_dp):.2f} pp | {all_m}/19 ({all_m/19*100:.1f}%) "
        f"| {_fmt_ms([per_seed_sk2b[s]['med_dpac'] for s in SEEDS], 2)} pp "
        f"| {_fmt_ms([per_seed_sk2b[s]['mean_dpac'] for s in SEEDS], 2)} pp "
        f"| {_fmt_ms([per_seed_sk2b[s]['match'] for s in SEEDS], 2)}/19 |"
    )
    lines.append(
        f"| `A0_GT >= 1% (n=15)` | {np.median(ge1_dp):.2f} pp | {np.mean(ge1_dp):.2f} pp | {ge1_m}/15 ({ge1_m/15*100:.1f}%) "
        f"| {_fmt_ms([per_seed_sk2b[s]['ge1_med'] for s in SEEDS], 2)} pp "
        f"| {_fmt_ms([per_seed_sk2b[s]['ge1_mean'] for s in SEEDS], 2)} pp "
        f"| {_fmt_ms([per_seed_sk2b[s]['ge1_match'] for s in SEEDS], 2)}/15 |"
    )
    lines.append(
        f"| `A0_GT < 1% (n=4)` | {np.median(lt1_dp):.2f} pp | {np.mean(lt1_dp):.2f} pp | {lt1_m}/4 ({lt1_m/4*100:.1f}%) "
        f"| {_fmt_ms([per_seed_sk2b[s]['lt1_med'] for s in SEEDS], 2)} pp "
        f"| {_fmt_ms([per_seed_sk2b[s]['lt1_mean'] for s in SEEDS], 2)} pp "
        f"| {_fmt_ms([per_seed_sk2b[s]['lt1_match'] for s in SEEDS], 2)}/4 |"
    )

    lines.append("\n### Matriks Konfusi (`seed 123`, n = 19)\n")
    lines.append("| GT \\ Pred | menurun | stabil | meningkat |")
    lines.append("|:----------|---:|---:|---:|")
    for bg in BADGES:
        lines.append(f"| `{bg}` | {cm_prod[bg]['menurun']} | {cm_prod[bg]['stabil']} | {cm_prod[bg]['meningkat']} |")

    lines.append("\n### Pasangan dengan Status Tren Tidak Cocok (`seed 123`)\n")
    if mismatches_prod:
        lines.append("| Pasien | Pasangan | A0_GT (%) | At_GT (%) | A0_AI (%) | At_AI (%) | PAC_GT (%) | PAC_AI (%) | Tren GT | Tren AI |")
        lines.append("|:-------|:---------|----------:|----------:|----------:|----------:|-----------:|-----------:|:--------|:--------|")
        for m in mismatches_prod:
            lines.append(f"| `{m['patient_id']}` | `{m['pair_id']}` | {m['a0_gt_pct']:.2f} | {m['at_gt_pct']:.2f} | {m['a0_ai_pct']:.2f} | {m['at_ai_pct']:.2f} | {m['pac_gt_pct']:+.2f} | {m['pac_ai_pct']:+.2f} | `{m['badge_gt']}` | `{m['badge_ai']}` |")
    else:
        lines.append("Tidak ada ketidakcocokan status tren pada `seed 123` (19/19 cocok!).")

    # SK-2c section
    lines.append("\n## 3. SK-2c — Sensitivitas Variasi Skala Foto (`k = 0,7`–`1,3`, `seed 123`)\n")
    lines.append("### Tabel C1 — Segmentasi per Faktor Skala (Luka Terpotong Dikeluarkan)\n")
    lines.append("| k | n_valid (keluar) | Mean Dice | Median RAE | Mean RAE |")
    lines.append("|--:|:----------------:|----------:|-----------:|---------:|")
    for k in K_FACTORS:
        val = [x for x in sk2c_by_k[k].values() if not x["clipped"]]
        ex = 27 - len(val)
        lines.append(
            f"| {k:.1f} | {len(val)} ({ex}) | {np.mean([x['dice'] for x in val]):.4f} "
            f"| {np.median([x['rae'] for x in val if not math.isnan(x['rae'])]):.4f} "
            f"| {np.mean([x['rae'] for x in val if not math.isnan(x['rae'])]):.4f} |"
        )

    lines.append("\n### Tabel C2 — Efek Skala ke PAC (Semua Pasangan Valid)\n")
    lines.append("| k | n_pair (keluar) | Med \\|ΔPAC vs GT(1)\\| | Med \\|ΔPAC vs semu_AI\\| | Med \\|ΔPAC vs semu_GT\\| | Berubah Tren |")
    lines.append("|--:|:---------------:|----------------------:|------------------------:|------------------------:|-------------:|")
    for r in sk2c_c2:
        lines.append(f"| {r['k']:.1f} | {r['n_valid']} ({r['n_clipped']}) | {r['med_gt1']:.2f} pp | {r['med_semu_ai']:.2f} pp | {r['med_semu_gt']:.2f} pp | {r['flips']}/{r['n_valid']} |")

    lines.append("\n### Tabel C3 — Subset `A0_GT >= 1%` pada SK-2c\n")
    lines.append("| k | n_pair | Med \\|ΔPAC vs GT(1)\\| | Med \\|ΔPAC vs semu_AI\\| | Berubah Tren |")
    lines.append("|--:|-------:|----------------------:|------------------------:|-------------:|")
    for r in sk2c_c3:
        lines.append(f"| {r['k']:.1f} | {r['n_valid']} | {r['med_gt1']:.2f} pp | {r['med_semu_ai']:.2f} pp | {r['flips']}/{r['n_valid']} |")

    # SK-2d section
    lines.append("\n## 4. SK-2d — Kalibrasi Penggaris Dua Titik (`Patient_15, 17, 18`, `seed 123`)\n")
    lines.append("### Luas Relatif (`%`) vs Terkalibrasi (`cm²`) per Pasangan\n")
    lines.append("| Pasien | PAC Rel GT | PAC Rel AI | ΔPAC Rel | Tren Rel (Cocok) | PAC cm² GT | PAC cm² AI | ΔPAC cm² | Tren cm² (Cocok) |")
    lines.append("|:-------|-----------:|-----------:|---------:|:----------------:|-----------:|-----------:|---------:|:----------------:|")
    for r in cal_pair_rows:
        lines.append(
            f"| `{r['patient_id']}` | {r['pac_rel_gt']:+.2f}% | {r['pac_rel_ai']:+.2f}% | {r['dpac_rel_pp']:+.2f} pp | `{r['badge_rel_gt']}`/`{r['badge_rel_ai']}` ({'Ya' if r['match_rel'] else 'Tidak'}) "
            f"| {r['pac_cm2_gt']:+.2f}% | {r['pac_cm2_ai']:+.2f}% | {r['dpac_cm2_pp']:+.2f} pp | `{r['badge_cm2_gt']}`/`{r['badge_cm2_ai']}` ({'Ya' if r['match_cm2'] else 'Tidak'}) |"
        )

    lines.append("\n### Simulasi Variasi Jarak (`k ∈ {0,8; 0,9; 1,1; 1,2}` pada `T2`)\n")
    lines.append("| Pasien | k | Valid Kal | Drift Relatif (pp) | Flip Rel | Drift cm² (pp) | Flip cm² |")
    lines.append("|:-------|--:|:---------:|-------------------:|:--------:|---------------:|:--------:|")
    for r in sim_rows:
        lines.append(
            f"| `{r['patient_id']}` | {r['k']:.1f} | {'Ya' if r['cal_valid'] else 'Tidak'} | {r['drift_rel_pp']:.2f} | {'Ya' if r['flip_rel'] else 'Tidak'} "
            f"| {r['drift_cm2_pp'] if r['drift_cm2_pp'] != '' else '-'} | {('Ya' if r['flip_cm2'] else 'Tidak') if r['flip_cm2'] != '' else '-'} |"
        )

    lines.append("\n### Sensitivitas Geser Klik Penggaris (1.000 pengulangan, `seed 123`)\n")
    lines.append("| Citra | Geser (px) | Δpx Dasar | Mean Err cm² (%) | P95 Err cm² (%) | Maks Err cm² (%) |")
    lines.append("|:------|-----------:|----------:|-----------------:|----------------:|-----------------:|")
    for r in jitter_rows:
        lines.append(f"| `{r['image_id']}` | {r['sigma_px']:.0f} | {r['delta_px_base']:.2f} | {r['mean_err_cm2_pct']:.3f}% | {r['p95_err_cm2_pct']:.3f}% | {r['max_err_cm2_pct']:.3f}% |")

    summary_path = OUT_DIR / "sk2_summary.md"
    summary_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"\nDONE! Saved complete SK-2 report to {summary_path}")


if __name__ == "__main__":
    main()
