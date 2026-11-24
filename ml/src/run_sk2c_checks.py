import argparse
from collections import defaultdict
import csv
from pathlib import Path
import sys
from typing import Any, Dict, List, Set, Tuple

import cv2
import numpy as np
from PIL import Image
import torch

SRC_DIR = Path(__file__).resolve().parent
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from data import DEFAULT_SPLIT_V2, WoundPreprocessor, load_split_samples
from metrics import calculate_metrics
from run_sk2c import (
    DEFAULT_DATASET_DIR,
    DEFAULT_EXP_DIR,
    K_FACTORS,
    OUT_DIR,
    PRIMARY_SEED,
    SEEDS,
    THRESHOLD,
    _fmt_ms,
    _load_seed_models,
    _patient_num,
    _visit_num,
    _warp_sample,
    _write_csv,
)

C2_KS = [0.7, 0.8, 0.9]
C3_KS = (0.9, 1.1)


def _read_csv(path: Path) -> List[Dict[str, str]]:
    with open(path, "r", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def _check_c1_common_subset(
    img_rows: List[Dict[str, str]],
) -> Tuple[List[Dict[str, Any]], List[str], List[str]]:
    all_ids: Set[str] = {r["image_id"] for r in img_rows}
    clipped_any: Set[str] = {r["image_id"] for r in img_rows if r["clipped"] == "True"}
    valid_ids = sorted(all_ids - clipped_any)
    excluded_ids = sorted(clipped_any)
    valid_set = set(valid_ids)

    c1_rows: List[Dict[str, Any]] = []
    for k in K_FACTORS:
        per_seed = {}
        for seed in SEEDS:
            sub = [
                r
                for r in img_rows
                if int(r["seed"]) == seed and abs(float(r["k"]) - k) < 1e-9 and r["image_id"] in valid_set
            ]
            assert len(sub) == len(valid_ids), f"Subset mismatch at k={k}, seed={seed}: {len(sub)}"
            assert all(r["clipped"] == "False" for r in sub)
            per_seed[seed] = {
                "mean_dice": float(np.mean([float(r["dice"]) for r in sub])),
                "median_rae": float(np.median([float(r["rae"]) for r in sub])),
                "mean_rae": float(np.mean([float(r["rae"]) for r in sub])),
            }

        s24 = per_seed[PRIMARY_SEED]
        dices = [per_seed[s]["mean_dice"] for s in SEEDS]
        mraes = [per_seed[s]["median_rae"] for s in SEEDS]
        araes = [per_seed[s]["mean_rae"] for s in SEEDS]
        c1_rows.append({
            "k": k,
            "n_subset": len(valid_ids),
            "dice_s2024": round(s24["mean_dice"], 6),
            "median_rae_s2024": round(s24["median_rae"], 6),
            "mean_rae_s2024": round(s24["mean_rae"], 6),
            "dice_3seed_mean": round(float(np.mean(dices)), 6),
            "dice_3seed_sd": round(float(np.std(dices, ddof=1)), 6),
            "median_rae_3seed_mean": round(float(np.mean(mraes)), 6),
            "median_rae_3seed_sd": round(float(np.std(mraes, ddof=1)), 6),
            "mean_rae_3seed_mean": round(float(np.mean(araes)), 6),
            "mean_rae_3seed_sd": round(float(np.std(araes, ddof=1)), 6),
        })
    return c1_rows, valid_ids, excluded_ids


def _check_c2_padding_fp(
    dataset_dir: Path,
    exp_dir: Path,
    ref_rows: List[Dict[str, str]],
) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    _, _, test_samples, _ = load_split_samples(
        dataset_dir=dataset_dir, split="v2", split_file=DEFAULT_SPLIT_V2
    )
    test_samples = sorted(
        test_samples, key=lambda r: (_patient_num(r["patient_id"]), _visit_num(r["time_point"]))
    )
    ref_lookup = {
        (int(r["seed"]), round(float(r["k"]), 1), r["image_id"]): {
            "gt_px": int(r["gt_wound_pixels"]),
            "pred_px": int(r["pred_wound_pixels"]),
            "dice": float(r["dice"]),
            "rae": float(r["rae"]),
        }
        for r in ref_rows
    }

    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    models = _load_seed_models(exp_dir, device)
    preprocessor = WoundPreprocessor(image_size=256, normalization="zero_one")

    orig_cache: Dict[str, Tuple[np.ndarray, np.ndarray]] = {}
    for s in test_samples:
        img_rgb = np.array(Image.open(s["image_path"]).convert("RGB"))
        mask_u8 = (np.array(Image.open(s["mask_path"]).convert("L")) > 127).astype(np.uint8) * 255
        orig_cache[s["image_id"]] = (img_rgb, mask_u8)

    per_img_logs: Dict[Tuple[float, int], List[Dict[str, Any]]] = defaultdict(list)
    for k in C2_KS:
        for s in test_samples:
            iid = s["image_id"]
            img_rgb, mask_u8 = orig_cache[iid]
            h, w = mask_u8.shape
            w_img, w_mask, _ = _warp_sample(img_rgb, mask_u8, k)

            ys, xs = np.nonzero(mask_u8 > 0)
            cx, cy = float(xs.mean()), float(ys.mean())
            mat = np.array([[k, 0.0, (1.0 - k) * cx], [0.0, k, (1.0 - k) * cy]], dtype=np.float32)
            valid_orig = cv2.warpAffine(
                np.full((h, w), 255, dtype=np.uint8),
                mat,
                (w, h),
                flags=cv2.INTER_NEAREST,
                borderMode=cv2.BORDER_CONSTANT,
                borderValue=0,
            )

            img_t = preprocessor.preprocess_image(Image.fromarray(w_img)).unsqueeze(0).to(device)
            mask_t = preprocessor.preprocess_mask(Image.fromarray(w_mask)).unsqueeze(0).to(device)
            valid_t = preprocessor.preprocess_mask(Image.fromarray(valid_orig)).unsqueeze(0).to(device)
            pad_t = 1.0 - valid_t
            assert int(torch.count_nonzero(mask_t * pad_t).item()) == 0, f"GT in padding: {iid} k={k}"

            gt_px = int(torch.count_nonzero(mask_t[0, 0] > 0).item())
            for seed in SEEDS:
                with torch.no_grad():
                    pred_t = (torch.sigmoid(models[seed](img_t)) >= THRESHOLD).float()
                pred_px = int(torch.count_nonzero(pred_t[0, 0] > 0).item())
                ref = ref_lookup[(seed, round(k, 1), iid)]
                assert gt_px == ref["gt_px"] and pred_px == ref["pred_px"], (
                    f"Parity mismatch {iid} k={k} s={seed}: {pred_px} != {ref['pred_px']}"
                )

                pad_px = int(torch.count_nonzero(pred_t[0, 0] * pad_t[0, 0] > 0).item())
                pred_nopad = pred_t[0, 0] * valid_t[0, 0]
                nopad_px = int(torch.count_nonzero(pred_nopad > 0).item())
                seg_before = calculate_metrics(pred_t[0, 0], mask_t[0, 0])
                seg_after = calculate_metrics(pred_nopad, mask_t[0, 0])
                rae_before = abs(pred_px - gt_px) / max(gt_px, 1)
                rae_after = abs(nopad_px - gt_px) / max(gt_px, 1)

                per_img_logs[(k, seed)].append({
                    "image_id": iid,
                    "pred_px": pred_px,
                    "pad_px": pad_px,
                    "pad_prop": (pad_px / pred_px) if pred_px > 0 else 0.0,
                    "dice_before": seg_before["dice"],
                    "dice_after": seg_after["dice"],
                    "rae_before": rae_before,
                    "rae_after": rae_after,
                })

    summary_rows: List[Dict[str, Any]] = []
    top_fp_notes: List[Dict[str, Any]] = []
    for k in C2_KS:
        for seed in SEEDS:
            items = per_img_logs[(k, seed)]
            tot_pred = sum(x["pred_px"] for x in items)
            tot_pad = sum(x["pad_px"] for x in items)
            d_bef = float(np.mean([x["dice_before"] for x in items]))
            d_aft = float(np.mean([x["dice_after"] for x in items]))
            mr_bef = float(np.median([x["rae_before"] for x in items]))
            mr_aft = float(np.median([x["rae_after"] for x in items]))
            ar_bef = float(np.mean([x["rae_before"] for x in items]))
            ar_aft = float(np.mean([x["rae_after"] for x in items]))

            summary_rows.append({
                "k": k,
                "seed": seed,
                "n_images": len(items),
                "n_imgs_with_pad_fp": sum(1 for x in items if x["pad_px"] > 0),
                "total_pred_px": tot_pred,
                "total_pad_pred_px": tot_pad,
                "pooled_pad_prop_pct": round((tot_pad / max(tot_pred, 1)) * 100.0, 4),
                "mean_img_pad_prop_pct": round(float(np.mean([x["pad_prop"] * 100.0 for x in items])), 4),
                "median_img_pad_prop_pct": round(float(np.median([x["pad_prop"] * 100.0 for x in items])), 4),
                "max_img_pad_prop_pct": round(max(x["pad_prop"] * 100.0 for x in items), 4),
                "dice_before": round(d_bef, 6),
                "dice_after": round(d_aft, 6),
                "delta_dice": round(d_aft - d_bef, 6),
                "median_rae_before": round(mr_bef, 6),
                "median_rae_after": round(mr_aft, 6),
                "mean_rae_before": round(ar_bef, 6),
                "mean_rae_after": round(ar_aft, 6),
            })
            if seed == PRIMARY_SEED:
                offenders = sorted([x for x in items if x["pad_px"] > 0], key=lambda x: x["pad_px"], reverse=True)
                top_fp_notes.append({"k": k, "top": offenders[:3]})
    return summary_rows, top_fp_notes


def _check_c3_boundary(pair_rows: List[Dict[str, str]]) -> List[Dict[str, Any]]:
    out: List[Dict[str, Any]] = []
    for r in pair_rows:
        k = round(float(r["k"]), 1)
        if k not in C3_KS or r["clipped"] != "False" or r["trend_changed_vs_k1"] != "True":
            continue
        pac_gt = float(r["pac_gt_k1"])
        a0_gt = float(r["a0_gt_k1"])
        dist_pm5 = min(abs(pac_gt - 5.0), abs(pac_gt + 5.0))
        within_5pp = dist_pm5 <= 5.0
        a0_lt1 = a0_gt < 1.0
        out.append({
            "k": k,
            "seed": int(r["seed"]),
            "patient_id": r["patient_id"],
            "visit_id": r["visit_id"],
            "a0_gt_k1": round(a0_gt, 4),
            "pac_gt_k1": round(pac_gt, 4),
            "dist_to_pm5_pp": round(dist_pm5, 4),
            "within_5pp_of_pm5": within_5pp,
            "a0_gt_lt_1pct": a0_lt1,
            "either_flag": within_5pp or a0_lt1,
            "pac_ai_k1": round(float(r["pac_ai_k1"]), 4),
            "pac_ai_k": round(float(r["pac_ai_k"]), 4),
            "trend_gt_k1": r["trend_gt_k1"],
            "trend_ai_k1": r["trend_ai_k1"],
            "trend_ai_k": r["trend_ai_k"],
        })
    return sorted(out, key=lambda x: (x["k"], x["seed"], _patient_num(x["patient_id"]), x["visit_id"]))


def _append_checks_md(
    md_path: Path,
    c1_rows: List[Dict[str, Any]],
    valid_ids: List[str],
    excluded_ids: List[str],
    c2_rows: List[Dict[str, Any]],
    top_fp_notes: List[Dict[str, Any]],
    c3_rows: List[Dict[str, Any]],
) -> None:
    existing = md_path.read_text(encoding="utf-8") if md_path.is_file() else ""
    head = existing.split("\n## Cek Tambahan SK-2c")[0].rstrip()

    lines = [
        head,
        "",
        "---",
        "",
        "## Cek Tambahan SK-2c",
        "",
        f"### C1 — Subset Citra Non-Terpotong di Semua `k` (`n={len(valid_ids)}`, Dikeluarkan `n={len(excluded_ids)}`: {', '.join(excluded_ids)})",
        "",
        "| k | n_subset | Dice s2024 | Median RAE s2024 | Mean RAE s2024 | Dice (3-seed) | Median RAE (3-seed) | Mean RAE (3-seed) |",
        "|--:|---------:|-----------:|-----------------:|---------------:|--------------:|--------------------:|------------------:|",
    ]
    for r in c1_rows:
        lines.append(
            f"| {r['k']:.1f} | {r['n_subset']} | {r['dice_s2024']:.4f} | {r['median_rae_s2024']:.4f} | {r['mean_rae_s2024']:.4f} | "
            f"{r['dice_3seed_mean']:.4f} ± {r['dice_3seed_sd']:.4f} | {r['median_rae_3seed_mean']:.4f} ± {r['median_rae_3seed_sd']:.4f} | "
            f"{r['mean_rae_3seed_mean']:.4f} ± {r['mean_rae_3seed_sd']:.4f} |"
        )

    lines.extend([
        "",
        "### C2 — Piksel Prediksi pada Area Padding saat `k < 1` (`27` Citra)",
        "",
        "| k | Seed / Ringkasan | Citra dgn FP Pad | Pad / Total Pred (%) | Mean Prop/Citra (%) | Dice (Sebelum → Sesudah Buang Pad) | Median RAE (Sebelum → Sesudah) |",
        "|--:|:-----------------|:---------------:|---------------------:|--------------------:|:------------------------------------|:-------------------------------|",
    ])
    for k in C2_KS:
        sub = [r for r in c2_rows if abs(r["k"] - k) < 1e-9]
        s24 = next(r for r in sub if r["seed"] == PRIMARY_SEED)
        lines.append(
            f"| {k:.1f} | `seed2024` | {s24['n_imgs_with_pad_fp']}/27 | "
            f"{s24['pooled_pad_prop_pct']:.2f}% ({s24['total_pad_pred_px']}/{s24['total_pred_px']}) | "
            f"{s24['mean_img_pad_prop_pct']:.2f}% | {s24['dice_before']:.4f} → {s24['dice_after']:.4f} ({s24['delta_dice']:+.4f}) | "
            f"{s24['median_rae_before']:.4f} → {s24['median_rae_after']:.4f} |"
        )
        lines.append(
            f"| {k:.1f} | `3-seed` | {_fmt_ms([r['n_imgs_with_pad_fp'] for r in sub], 2)}/27 | "
            f"{_fmt_ms([r['pooled_pad_prop_pct'] for r in sub], 2)}% | {_fmt_ms([r['mean_img_pad_prop_pct'] for r in sub], 2)}% | "
            f"{_fmt_ms([r['dice_before'] for r in sub])} → {_fmt_ms([r['dice_after'] for r in sub])} | "
            f"{_fmt_ms([r['median_rae_before'] for r in sub])} → {_fmt_ms([r['median_rae_after'] for r in sub])} |"
        )
    for item in top_fp_notes:
        desc = ", ".join(f"{x['image_id']} ({x['pad_px']} px / {x['pad_prop']*100:.1f}%)" for x in item["top"]) or "tidak ada"
        lines.append(f"- Top FP padding `seed2024` pada `k={item['k']:.1f}`: {desc}.")

    lines.extend([
        "",
        "### C3 — Audit Ambang ±5% & Baseline `<1%` pada Pasangan Berubah Tren (`k=0.9` dan `k=1.1`)",
        "",
    ])
    for label, sub in [
        ("seed2024", [r for r in c3_rows if r["seed"] == PRIMARY_SEED]),
        ("Semua 3 seed", c3_rows),
    ]:
        for k in C3_KS:
            sk = [r for r in sub if abs(r["k"] - k) < 1e-9]
            n_w = sum(1 for r in sk if r["within_5pp_of_pm5"])
            n_lt1 = sum(1 for r in sk if r["a0_gt_lt_1pct"])
            n_eith = sum(1 for r in sk if r["either_flag"])
            lines.append(
                f"- **{label}, `k={k:.1f}`** (`n={len(sk)}`): `PAC_GT(1)` dalam ±5 pp batas = {n_w}/{len(sk)}, `A0_GT < 1%` = {n_lt1}/{len(sk)}, salah satu/keduanya = **{n_eith}/{len(sk)}**."
            )

    lines.extend([
        "",
        "| k | Seed | Kunjungan | A0_GT (%) | PAC_GT(1) (%) | Jarak ke ±5% (pp) | ≤5 pp dari ±5% | A0_GT < 1% | PAC_AI(1 → k) | Tren AI (1 → k) |",
        "|--:|-----:|:----------|----------:|--------------:|------------------:|:--------------:|:----------:|--------------:|:----------------|",
    ])
    for r in c3_rows:
        lines.append(
            f"| {r['k']:.1f} | {r['seed']} | `{r['visit_id']}` | {r['a0_gt_k1']:.2f} | {r['pac_gt_k1']:+.2f} | "
            f"{r['dist_to_pm5_pp']:.2f} | {'Ya' if r['within_5pp_of_pm5'] else 'Tidak'} | {'Ya' if r['a0_gt_lt_1pct'] else 'Tidak'} | "
            f"{r['pac_ai_k1']:+.2f} → {r['pac_ai_k']:+.2f} | `{r['trend_ai_k1']}` → `{r['trend_ai_k']}` |"
        )

    md_path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def run_checks(dataset_dir: Path, exp_dir: Path) -> None:
    sk2_dir = exp_dir / "sk2"
    img_rows = _read_csv(sk2_dir / "sk2c_per_image.csv")
    pair_rows = _read_csv(sk2_dir / "sk2c_per_pair.csv")

    c1_rows, valid_ids, excluded_ids = _check_c1_common_subset(img_rows)
    c2_rows, top_fp_notes = _check_c2_padding_fp(dataset_dir, exp_dir, img_rows)
    c3_rows = _check_c3_boundary(pair_rows)

    _write_csv(sk2_dir / "sk2c_check_c1_subset.csv", c1_rows)
    _write_csv(sk2_dir / "sk2c_check_c2_padding.csv", c2_rows)
    _write_csv(sk2_dir / "sk2c_check_c3_boundary.csv", c3_rows)
    _append_checks_md(
        sk2_dir / "sk2_summary.md", c1_rows, valid_ids, excluded_ids, c2_rows, top_fp_notes, c3_rows
    )
    print(f"SK-2c checks complete (C1 n={len(valid_ids)}, C2 rows={len(c2_rows)}, C3 rows={len(c3_rows)}).")


def main() -> None:
    parser = argparse.ArgumentParser(description="Additional verification checks on SK-2c results.")
    parser.add_argument("--dataset-dir", type=Path, default=DEFAULT_DATASET_DIR)
    parser.add_argument("--exp-dir", type=Path, default=DEFAULT_EXP_DIR)
    args = parser.parse_args()
    run_checks(args.dataset_dir, args.exp_dir)


if __name__ == "__main__":
    main()
