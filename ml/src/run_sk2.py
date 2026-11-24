import csv
from collections import defaultdict
from pathlib import Path
import sys
from typing import Any, Dict, List, Tuple

import numpy as np
from scipy.stats import pearsonr

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "backend"))

from app.services.pac import (  # noqa: E402
    LOW_BASELINE_THRESHOLD_PCT,
    calculate_relative_area,
    evaluate_pac_and_trend,
)

INPUT_CSV = REPO_ROOT / "ml" / "experiments" / "sk1_per_image.csv"
OUT_DIR = REPO_ROOT / "ml" / "experiments" / "sk2"
ARCH = "resnet34_pretrained"
NORM = "zero_one"
SEEDS = [42, 123, 2024]
PRIMARY_SEED = 2024
BADGES = ["menurun", "stabil", "meningkat"]
SIZE_GROUPS = ["Semua", "<2%", "2-20%", ">20%"]


def _patient_num(patient_id: str) -> int:
    return int(patient_id.split("_")[1])


def _visit_num(time_point: str) -> int:
    return int(time_point[1:])


def _size_group(area_pct: float) -> str:
    if area_pct < 2.0:
        return "<2%"
    if area_pct <= 20.0:
        return "2-20%"
    return ">20%"


def _fmt_ms(vals: List[float], digits: int = 4) -> str:
    arr = np.asarray(vals, dtype=np.float64)
    sd = float(np.std(arr, ddof=1)) if len(arr) > 1 else 0.0
    return f"{np.mean(arr):.{digits}f} ± {sd:.{digits}f}"


def load_sk1_rows() -> Dict[int, List[Dict[str, Any]]]:
    by_seed: Dict[int, List[Dict[str, Any]]] = defaultdict(list)
    with open(INPUT_CSV, "r", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            if row["arch"] != ARCH or row["norm"] != NORM:
                continue
            seed = int(row["seed"])
            if seed not in SEEDS:
                continue
            gt_px = int(row["gt_wound_pixels"])
            pred_px = int(row["pred_wound_pixels"])
            a_gt = calculate_relative_area(gt_px)
            a_pred = calculate_relative_area(pred_px)
            assert abs(a_gt - float(row["gt_area_pct"])) < 1e-9
            assert abs(a_pred - float(row["pred_area_pct"])) < 1e-9
            by_seed[seed].append(
                {
                    "seed": seed,
                    "patient_id": row["patient_id"],
                    "time_point": row["time_point"],
                    "image_id": row["image_id"],
                    "gt_px": gt_px,
                    "pred_px": pred_px,
                    "a_gt": a_gt,
                    "a_pred": a_pred,
                    "group": _size_group(a_gt),
                }
            )
    for seed in SEEDS:
        assert len(by_seed[seed]) == 27, f"Seed {seed}: expected 27 rows, got {len(by_seed[seed])}"
    return by_seed


def compute_sk2a(
    by_seed: Dict[int, List[Dict[str, Any]]],
) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    by_seed_img = {
        seed: {r["image_id"]: r for r in rows} for seed, rows in by_seed.items()
    }
    ordered_imgs = sorted(
        by_seed[PRIMARY_SEED],
        key=lambda r: (_patient_num(r["patient_id"]), _visit_num(r["time_point"])),
    )

    per_img_rows: List[Dict[str, Any]] = []
    for base in ordered_imgs:
        iid = base["image_id"]
        a_gt = base["a_gt"]
        preds = [by_seed_img[s][iid]["a_pred"] for s in SEEDS]
        raes = [abs(p - a_gt) / a_gt for p in preds]
        signed_rels = [(p - a_gt) / a_gt for p in preds]
        diffs_pp = [p - a_gt for p in preds]
        p2024 = by_seed_img[PRIMARY_SEED][iid]["a_pred"]
        per_img_rows.append(
            {
                "patient_id": base["patient_id"],
                "time_point": base["time_point"],
                "image_id": iid,
                "size_group": base["group"],
                "gt_wound_pixels": base["gt_px"],
                "a_gt_pct": a_gt,
                "seed2024_pred_pixels": by_seed_img[PRIMARY_SEED][iid]["pred_px"],
                "seed2024_a_pred_pct": p2024,
                "seed2024_rae_abs": abs(p2024 - a_gt) / a_gt,
                "seed2024_rel_err_signed": (p2024 - a_gt) / a_gt,
                "seed2024_diff_pp": p2024 - a_gt,
                "seed42_a_pred_pct": by_seed_img[42][iid]["a_pred"],
                "seed123_a_pred_pct": by_seed_img[123][iid]["a_pred"],
                "mean_a_pred_pct": float(np.mean(preds)),
                "sd_a_pred_pct": float(np.std(preds, ddof=1)),
                "mean_rae_abs": float(np.mean(raes)),
                "sd_rae_abs": float(np.std(raes, ddof=1)),
                "mean_rel_err_signed": float(np.mean(signed_rels)),
                "sd_rel_err_signed": float(np.std(signed_rels, ddof=1)),
                "mean_diff_pp": float(np.mean(diffs_pp)),
                "sd_diff_pp": float(np.std(diffs_pp, ddof=1)),
            }
        )

    group_stats: Dict[str, Any] = {}
    for grp in SIZE_GROUPS:
        per_seed_grp: Dict[int, Dict[str, float]] = {}
        for seed in SEEDS:
            sub = [
                r
                for r in by_seed[seed]
                if grp == "Semua" or r["group"] == grp
            ]
            a_gt_arr = np.array([r["a_gt"] for r in sub], dtype=np.float64)
            a_pr_arr = np.array([r["a_pred"] for r in sub], dtype=np.float64)
            rel_signed = (a_pr_arr - a_gt_arr) / a_gt_arr
            rae_abs = np.abs(rel_signed)
            diff_pp = a_pr_arr - a_gt_arr
            r_val, p_val = pearsonr(a_pr_arr, a_gt_arr)
            per_seed_grp[seed] = {
                "n": len(sub),
                "median_rae": float(np.median(rae_abs)),
                "mean_rae": float(np.mean(rae_abs)),
                "bias_rel": float(np.mean(rel_signed)),
                "bias_pp": float(np.mean(diff_pp)),
                "mae_pp": float(np.mean(np.abs(diff_pp))),
                "pearson_r": float(r_val),
                "pearson_p": float(p_val),
            }
        group_stats[grp] = {
            "n": per_seed_grp[PRIMARY_SEED]["n"],
            "seed2024": per_seed_grp[PRIMARY_SEED],
            "per_seed": per_seed_grp,
        }

    return per_img_rows, group_stats


def _confusion_counts(rows: List[Dict[str, Any]]) -> Dict[str, Dict[str, int]]:
    col_keys = BADGES + ["tidak_dapat_dihitung"]
    mat = {g: {p: 0 for p in col_keys} for g in BADGES}
    for r in rows:
        mat[r["trend_gt"]][r["trend_pred"]] += 1
    return mat


def compute_sk2b(
    by_seed: Dict[int, List[Dict[str, Any]]],
) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    pair_rows: List[Dict[str, Any]] = []
    for seed in SEEDS:
        by_pat: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
        for r in by_seed[seed]:
            by_pat[r["patient_id"]].append(r)

        seed_pairs: List[Dict[str, Any]] = []
        for pat in sorted(by_pat, key=_patient_num):
            visits = sorted(by_pat[pat], key=lambda x: _visit_num(x["time_point"]))
            base = visits[0]
            assert base["time_point"] == "T1", f"Expected T1 baseline for {pat}"
            for curr in visits[1:]:
                delta_gt, pac_gt, badge_gt, _ = evaluate_pac_and_trend(
                    base["a_gt"], curr["a_gt"]
                )
                delta_pr, pac_pr, badge_pr, _ = evaluate_pac_and_trend(
                    base["a_pred"], curr["a_pred"]
                )
                assert pac_gt is not None
                pac_diff = (pac_pr - pac_gt) if pac_pr is not None else None
                seed_pairs.append(
                    {
                        "seed": seed,
                        "patient_id": pat,
                        "baseline_id": base["image_id"],
                        "visit_id": curr["image_id"],
                        "time_point": curr["time_point"],
                        "a0_gt_pct": base["a_gt"],
                        "at_gt_pct": curr["a_gt"],
                        "a0_pred_pct": base["a_pred"],
                        "at_pred_pct": curr["a_pred"],
                        "low_baseline_gt": base["a_gt"] < LOW_BASELINE_THRESHOLD_PCT,
                        "delta_a_gt_pp": delta_gt,
                        "delta_a_pred_pp": delta_pr,
                        "pac_gt_pct": pac_gt,
                        "pac_pred_pct": pac_pr,
                        "pac_diff_pp": pac_diff,
                        "abs_pac_diff_pp": abs(pac_diff) if pac_diff is not None else None,
                        "trend_gt": badge_gt,
                        "trend_pred": badge_pr,
                        "trend_match": badge_pr == badge_gt,
                    }
                )
        assert len(seed_pairs) == 19, f"Expected 19 pairs for seed {seed}"
        pair_rows.extend(seed_pairs)

    subsets = {
        "Semua (n=19)": lambda r: True,
        "A0_GT >= 1% (n=15)": lambda r: not r["low_baseline_gt"],
        "A0_GT < 1% (n=4)": lambda r: r["low_baseline_gt"],
    }
    summary: Dict[str, Any] = {}
    for label, pred_fn in subsets.items():
        per_seed_sub: Dict[int, Dict[str, Any]] = {}
        for seed in SEEDS:
            sub = [r for r in pair_rows if r["seed"] == seed and pred_fn(r)]
            diffs = [r["abs_pac_diff_pp"] for r in sub if r["abs_pac_diff_pp"] is not None]
            matches = sum(1 for r in sub if r["trend_match"])
            per_seed_sub[seed] = {
                "n": len(sub),
                "n_valid_pac": len(diffs),
                "median_abs_pac_diff": float(np.median(diffs)) if diffs else float("nan"),
                "mean_abs_pac_diff": float(np.mean(diffs)) if diffs else float("nan"),
                "matches": matches,
                "accuracy": matches / len(sub),
                "confusion": _confusion_counts(sub),
            }
        summary[label] = {"seed2024": per_seed_sub[PRIMARY_SEED], "per_seed": per_seed_sub}

    return pair_rows, summary


def write_csv(path: Path, rows: List[Dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)


def render_summary_md(
    sk2a_stats: Dict[str, Any],
    sk2b_rows: List[Dict[str, Any]],
    sk2b_stats: Dict[str, Any],
) -> str:
    lines = [
        "# Ringkasan Evaluasi SK-2 (`resnet34_pretrained × zero_one`, `split_v2`)",
        "",
        "Model utama: `resnet34_pretrained_zero_one_seed2024` (`val_dice = 0.7899`). Reliabilitas: 3 seed (`42, 123, 2024`).",
        "Logika luas relatif, PAC, dan klasifikasi tren diimpor langsung dari `backend/app/services/pac.py`.",
        "",
        "## C3. SK-2a — Ringkasan Galat Luas (`27` Citra Uji)",
        "",
        "### Seed Utama (`seed2024`)",
        "",
        "| Kelompok Luas GT | n | Median RAE | Mean RAE | Bias Bertanda | Bias (pp) | MAE (pp) | Pearson r | p-value |",
        "|:-----------------|--:|-----------:|---------:|--------------:|----------:|---------:|----------:|--------:|",
    ]
    for grp in SIZE_GROUPS:
        s = sk2a_stats[grp]["seed2024"]
        lines.append(
            f"| `{grp}` | {s['n']} | {s['median_rae']:.4f} | {s['mean_rae']:.4f} | "
            f"{s['bias_rel']:+.4f} | {s['bias_pp']:+.4f} | {s['mae_pp']:.4f} | "
            f"{s['pearson_r']:.4f} | {s['pearson_p']:.2e} |"
        )

    lines.extend(
        [
            "",
            "### Rata-rata ± SD Tiga Seed (`42, 123, 2024`)",
            "",
            "| Kelompok Luas GT | n | Median RAE | Mean RAE | Bias Bertanda | Bias (pp) | MAE (pp) | Pearson r |",
            "|:-----------------|--:|-----------:|---------:|--------------:|----------:|---------:|----------:|",
        ]
    )
    for grp in SIZE_GROUPS:
        ps = [sk2a_stats[grp]["per_seed"][s] for s in SEEDS]
        lines.append(
            f"| `{grp}` | {ps[0]['n']} | "
            f"{_fmt_ms([x['median_rae'] for x in ps])} | "
            f"{_fmt_ms([x['mean_rae'] for x in ps])} | "
            f"{_fmt_ms([x['bias_rel'] for x in ps])} | "
            f"{_fmt_ms([x['bias_pp'] for x in ps])} | "
            f"{_fmt_ms([x['mae_pp'] for x in ps])} | "
            f"{_fmt_ms([x['pearson_r'] for x in ps])} |"
        )

    lines.extend(
        [
            "",
            "## D4 & D5. SK-2b — Ringkasan Galat PAC & Kecocokan Tren (`19` Pasangan Kunjungan)",
            "",
            "### Ringkasan `seed2024` & Rata-rata ± SD Tiga Seed",
            "",
            "| Kelompok Pasangan | Median \\|ΔPAC\\| (s2024) | Mean \\|ΔPAC\\| (s2024) | Cocok Tren (s2024) | Median \\|ΔPAC\\| (3-seed) | Mean \\|ΔPAC\\| (3-seed) | Cocok Tren (3-seed) |",
            "|:------------------|------------------------:|----------------------:|-------------------:|-------------------------:|-----------------------:|--------------------:|",
        ]
    )
    for label in ["Semua (n=19)", "A0_GT >= 1% (n=15)", "A0_GT < 1% (n=4)"]:
        s24 = sk2b_stats[label]["seed2024"]
        ps = [sk2b_stats[label]["per_seed"][s] for s in SEEDS]
        lines.append(
            f"| `{label}` | {s24['median_abs_pac_diff']:.2f} pp | {s24['mean_abs_pac_diff']:.2f} pp | "
            f"{s24['matches']}/{s24['n']} ({s24['accuracy']*100:.1f}%) | "
            f"{_fmt_ms([x['median_abs_pac_diff'] for x in ps], 2)} pp | "
            f"{_fmt_ms([x['mean_abs_pac_diff'] for x in ps], 2)} pp | "
            f"{_fmt_ms([x['matches'] for x in ps], 2)}/{s24['n']} ({_fmt_ms([x['accuracy']*100 for x in ps], 1)}%) |"
        )

    lines.extend(["", "### Rincian Per Seed (Semua `19` Pasangan)", "", "| Seed | Median \\|ΔPAC\\| | Mean \\|ΔPAC\\| | Kecocokan 3 Kelas |", "|-----:|-----------------:|---------------:|------------------:|"])
    for seed in SEEDS:
        st = sk2b_stats["Semua (n=19)"]["per_seed"][seed]
        lines.append(
            f"| {seed} | {st['median_abs_pac_diff']:.2f} pp | {st['mean_abs_pac_diff']:.2f} pp | "
            f"{st['matches']}/{st['n']} ({st['accuracy']*100:.1f}%) |"
        )

    s24_cm = sk2b_stats["Semua (n=19)"]["seed2024"]["confusion"]
    has_uncomp = any(s24_cm[g]["tidak_dapat_dihitung"] > 0 for g in BADGES)
    cols = BADGES + (["tidak_dapat_dihitung"] if has_uncomp else [])
    lines.extend(["", "### Matriks Konfusi (`seed2024`, n=19)", "", "| GT \\ Pred | " + " | ".join(cols) + " |", "|:----------|" + "|".join(["---:" for _ in cols]) + "|"])
    for g in BADGES:
        lines.append("| `" + g + "` | " + " | ".join(str(s24_cm[g][c]) for c in cols) + " |")

    lines.extend(["", "### Matriks Konfusi Agregat 3 Seed (57 Pasangan-Seed)", ""])
    agg_cm = {g: {c: sum(sk2b_stats["Semua (n=19)"]["per_seed"][s]["confusion"][g][c] for s in SEEDS) for c in BADGES + ["tidak_dapat_dihitung"]} for g in BADGES}
    has_uncomp_agg = any(agg_cm[g]["tidak_dapat_dihitung"] > 0 for g in BADGES)
    cols_agg = BADGES + (["tidak_dapat_dihitung"] if has_uncomp_agg else [])
    lines.extend(["| GT \\ Pred | " + " | ".join(cols_agg) + " |", "|:----------|" + "|".join(["---:" for _ in cols_agg]) + "|"])
    for g in BADGES:
        lines.append("| `" + g + "` | " + " | ".join(str(agg_cm[g][c]) for c in cols_agg) + " |")

    mismatches = [r for r in sk2b_rows if not r["trend_match"]]
    lines.extend(
        [
            "",
            f"### Pasangan dengan Status Tren Tidak Cocok ({len(mismatches)} kejadian dari 57 evaluasi)",
            "",
            "| Seed | Pasien | Kunjungan | A0_GT (%) | At_GT (%) | A0_AI (%) | At_AI (%) | PAC_GT (%) | PAC_AI (%) | Tren GT | Tren AI |",
            "|-----:|:-------|:----------|----------:|----------:|----------:|----------:|-----------:|-----------:|:--------|:--------|",
        ]
    )
    for r in mismatches:
        pac_pr_str = f"{r['pac_pred_pct']:+.2f}" if r["pac_pred_pct"] is not None else "N/A"
        lines.append(
            f"| {r['seed']} | `{r['patient_id']}` | `{r['visit_id']}` | {r['a0_gt_pct']:.2f} | {r['at_gt_pct']:.2f} | "
            f"{r['a0_pred_pct']:.2f} | {r['at_pred_pct']:.2f} | {r['pac_gt_pct']:+.2f} | {pac_pr_str} | "
            f"`{r['trend_gt']}` | `{r['trend_pred']}` |"
        )
    return "\n".join(lines) + "\n"


def main() -> None:
    by_seed = load_sk1_rows()
    sk2a_rows, sk2a_stats = compute_sk2a(by_seed)
    sk2b_rows, sk2b_stats = compute_sk2b(by_seed)

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    write_csv(OUT_DIR / "sk2a_per_image.csv", sk2a_rows)
    write_csv(OUT_DIR / "sk2b_per_pair.csv", sk2b_rows)
    summary_md = render_summary_md(sk2a_stats, sk2b_rows, sk2b_stats)
    (OUT_DIR / "sk2_summary.md").write_text(summary_md, encoding="utf-8")
    print(summary_md)


if __name__ == "__main__":
    main()
