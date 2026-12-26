"""Resume SK-2d using saved sk2a/2b/2c CSVs and generate complete sk2_summary.md."""

from __future__ import annotations

from collections import defaultdict
import csv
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
    get_model_identity,
    load_segmentation_model,
    run_model_segmentation,
)
from run_sk2_resnext50 import (
    BADGES,
    BENCH_PER_IMAGE,
    CALIB_CSV,
    DATASET_ROOT,
    JITTER_SIGMAS,
    K_FACTORS,
    N_JITTER,
    OUT_DIR,
    SEEDS,
    SIM_K_FACTORS,
    SIZE_GROUPS,
    _discover_test_assets,
    _encode_png_bytes,
    _fmt_ms,
    _load_3seed_bench,
    _load_rgb_and_mask,
    _pearson,
    _warp_sample_pil,
    _write_csv,
)


def main() -> None:
    load_segmentation_model(require_exists=True)
    ident = get_model_identity()
    samples = _discover_test_assets()
    by_id = {s["image_id"]: s for s in samples}
    bench_3seed = _load_3seed_bench()

    # Load saved SK-2a, SK-2b, SK-2c CSVs
    sk2a_rows = list(csv.DictReader((OUT_DIR / "sk2a_per_image.csv").open(encoding="utf-8")))
    sk2b_rows = list(csv.DictReader((OUT_DIR / "sk2b_per_pair.csv").open(encoding="utf-8")))
    sk2c_img_rows = list(csv.DictReader((OUT_DIR / "sk2c_per_image.csv").open(encoding="utf-8")))
    sk2c_pair_rows = list(csv.DictReader((OUT_DIR / "sk2c_per_pair.csv").open(encoding="utf-8")))

    sk2a_by_id = {r["image_id"]: r for r in sk2a_rows}

    # === SK-2d ===
    print("=== Running SK-2d on 6 ruler images + 12 warped T2 images ===")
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

    orig_cache: dict[str, tuple[np.ndarray, np.ndarray]] = {}
    cal_by_id: dict[str, dict[str, Any]] = {}
    cal_img_rows: list[dict[str, Any]] = []
    for iid in ["P15T_1", "P15T_2", "P17T_1", "P17T_2", "P18T_1", "P18T_2"]:
        rgb, gt_orig = _load_rgb_and_mask(by_id[iid])
        orig_cache[iid] = (rgb, gt_orig)
        h, w = rgb.shape[:2]
        ra = sk2a_by_id[iid]
        gt_px = int(ra["gt_px_256"])
        pred_px = int(ra["pred_px_256"])
        pt = calib_pts[iid]
        cal_ai = compute_and_validate_calibration(
            x1=pt["x1"], y1=pt["y1"], x2=pt["x2"], y2=pt["y2"],
            length_cm=pt["length_cm"], width_px=w, height_px=h,
            n_wound_px=pred_px,
        )
        cal_gt = compute_and_validate_calibration(
            x1=pt["x1"], y1=pt["y1"], x2=pt["x2"], y2=pt["y2"],
            length_cm=pt["length_cm"], width_px=w, height_px=h,
            n_wound_px=gt_px,
        )
        px_per_cm = cal_ai.delta_px / pt["length_cm"]
        a_gt_pct = float(ra["a_gt_pct"])
        a_ai_pct = float(ra["prod_seed123_a_pred_pct"])
        entry = {
            "image_id": iid,
            "w": w,
            "h": h,
            "pred_px": pred_px,
            "length_cm": pt["length_cm"],
            "delta_px": cal_ai.delta_px,
            "px_per_cm": px_per_cm,
            "scale_cm_per_px": cal_ai.scale_cm_per_px,
            "dice": float(ra["prod_seed123_dice"]),
            "a_gt_pct": a_gt_pct,
            "a_ai_pct": a_ai_pct,
            "rae_pct": float(ra["prod_seed123_rae"]),
            "a_gt_cm2": cal_gt.area_cm2,
            "a_ai_cm2": cal_ai.area_cm2,
            "rae_cm2": abs(cal_ai.area_cm2 - cal_gt.area_cm2) / cal_gt.area_cm2,
        }
        cal_by_id[iid] = entry
        cal_img_rows.append(
            {k: (round(v, 4) if isinstance(v, float) else v) for k, v in entry.items() if k != "pred_px"}
        )
    _write_csv(OUT_DIR / "sk2d_per_image.csv", cal_img_rows)

    cal_pair_rows: list[dict[str, Any]] = []
    for pnum in (15, 17, 18):
        c1, c2 = cal_by_id[f"P{pnum}T_1"], cal_by_id[f"P{pnum}T_2"]
        r_rel_gt = evaluate_visit_longitudinal(
            SimpleNamespace(area_pct=c1["a_gt_pct"], measure_mode="relative", area_cm2=None),
            SimpleNamespace(area_pct=c2["a_gt_pct"], measure_mode="relative", area_cm2=None),
        )
        r_rel_ai = evaluate_visit_longitudinal(
            SimpleNamespace(area_pct=c1["a_ai_pct"], measure_mode="relative", area_cm2=None),
            SimpleNamespace(area_pct=c2["a_ai_pct"], measure_mode="relative", area_cm2=None),
        )
        r_cm_gt = evaluate_visit_longitudinal(
            SimpleNamespace(area_pct=c1["a_gt_pct"], measure_mode="calibrated", area_cm2=c1["a_gt_cm2"]),
            SimpleNamespace(area_pct=c2["a_gt_pct"], measure_mode="calibrated", area_cm2=c2["a_gt_cm2"]),
        )
        r_cm_ai = evaluate_visit_longitudinal(
            SimpleNamespace(area_pct=c1["a_ai_pct"], measure_mode="calibrated", area_cm2=c1["a_ai_cm2"]),
            SimpleNamespace(area_pct=c2["a_ai_pct"], measure_mode="calibrated", area_cm2=c2["a_ai_cm2"]),
        )
        cal_pair_rows.append(
            {
                "patient_id": f"Patient_{pnum}",
                "pac_rel_gt": round(r_rel_gt.pac or 0.0, 2),
                "pac_rel_ai": round(r_rel_ai.pac or 0.0, 2),
                "dpac_rel_pp": round((r_rel_ai.pac or 0.0) - (r_rel_gt.pac or 0.0), 2),
                "badge_rel_gt": r_rel_gt.badge,
                "badge_rel_ai": r_rel_ai.badge,
                "match_rel": r_rel_gt.badge == r_rel_ai.badge,
                "pac_cm2_gt": round(r_cm_gt.pac or 0.0, 2),
                "pac_cm2_ai": round(r_cm_ai.pac or 0.0, 2),
                "dpac_cm2_pp": round((r_cm_ai.pac or 0.0) - (r_cm_gt.pac or 0.0), 2),
                "badge_cm2_gt": r_cm_gt.badge,
                "badge_cm2_ai": r_cm_ai.badge,
                "match_cm2": r_cm_gt.badge == r_cm_ai.badge,
            }
        )
    _write_csv(OUT_DIR / "sk2d_per_pair.csv", cal_pair_rows)

    sim_rows: list[dict[str, Any]] = []
    for pnum in (15, 17, 18):
        i1, i2 = f"P{pnum}T_1", f"P{pnum}T_2"
        rgb2, gt2_orig = orig_cache[i2]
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
            w_rgb, _, clipped, (cx, cy) = _warp_sample_pil(rgb2, gt2_orig, k)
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
            cal_ok, cm2_k, pac_cm_k, badge_cm_k, err_msg = True, None, None, "invalid", ""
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
                cal_ok, err_msg = False, str(exc)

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

    rng = np.random.default_rng(123)
    jitter_rows: list[dict[str, Any]] = []
    for iid in ["P15T_1", "P15T_2", "P17T_1", "P17T_2", "P18T_1", "P18T_2"]:
        c = cal_by_id[iid]
        pt = calib_pts[iid]
        n_px = c["pred_px"]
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

    # === Assemble complete sk2_summary.md ===
    # Recompute SK-2a group stats
    sk2a_prod_stats: dict[str, dict[str, Any]] = {}
    sk2a_3seed_stats: dict[str, dict[str, Any]] = {}
    for grp in SIZE_GROUPS:
        sub = [r for r in sk2a_rows if grp == "Semua" or r["size_group"] == grp]
        raes = [float(r["prod_seed123_rae"]) for r in sub]
        sres = [float(r["prod_seed123_sre"]) for r in sub]
        dpps = [float(r["prod_seed123_diff_pp"]) for r in sub]
        gts = [float(r["a_gt_pct"]) for r in sub]
        prs_p = [float(r["prod_seed123_a_pred_pct"]) for r in sub]
        sk2a_prod_stats[grp] = {
            "n": len(sub),
            "med_rae": float(np.median(raes)),
            "mean_rae": float(np.mean(raes)),
            "bias_sre": float(np.mean(sres)),
            "bias_pp": float(np.mean(dpps)),
            "mae_pp": float(np.mean([abs(v) for v in dpps])),
            "pearson_r": _pearson(gts, prs_p),
        }
        m_raes, mn_raes, b_sres, b_pps, ma_pps, prs = [], [], [], [], [], []
        for sd in SEEDS:
            ssub = [bench_3seed[sd][r["image_id"]] for r in sub]
            m_raes.append(float(np.median([x["rae"] for x in ssub])))
            mn_raes.append(float(np.mean([x["rae"] for x in ssub])))
            b_sres.append(float(np.mean([x["sre"] for x in ssub])))
            dps = [x["a_pred"] - x["a_gt"] for x in ssub]
            b_pps.append(float(np.mean(dps)))
            ma_pps.append(float(np.mean([abs(v) for v in dps])))
            prs.append(_pearson([x["a_gt"] for x in ssub], [x["a_pred"] for x in ssub]))
        sk2a_3seed_stats[grp] = {
            "n": len(sub),
            "med_rae": _fmt_ms(m_raes),
            "mean_rae": _fmt_ms(mn_raes),
            "bias_sre": _fmt_ms(b_sres),
            "bias_pp": _fmt_ms(b_pps),
            "mae_pp": _fmt_ms(ma_pps),
            "pearson_r": _fmt_ms(prs),
        }

    # Recompute SK-2b confusion matrix & 3-seed stats
    cm_prod = {b1: {b2: 0 for b2 in BADGES} for b1 in BADGES}
    mismatches_prod = []
    for r in sk2b_rows:
        cm_prod[r["badge_gt"]][r["badge_ai"]] += 1
        if r["match"] != "True":
            mismatches_prod.append(r)

    per_seed_sk2b: dict[int, dict[str, Any]] = {}
    for sd in SEEDS:
        adps, ge1_dp, lt1_dp = [], [], []
        m_all = m_ge1 = m_lt1 = 0
        for r in sk2b_rows:
            b_id, v_id = r["pair_id"].split("->")
            a0_gt, at_gt = bench_3seed[sd][b_id]["a_gt"], bench_3seed[sd][v_id]["a_gt"]
            a0_ai, at_ai = bench_3seed[sd][b_id]["a_pred"], bench_3seed[sd][v_id]["a_pred"]
            _, p_gt, bg_gt, _ = evaluate_pac_and_trend(a0_gt, at_gt)
            _, p_ai, bg_ai, _ = evaluate_pac_and_trend(a0_ai, at_ai)
            adp = abs((p_ai or 0.0) - (p_gt or 0.0))
            m = 1 if bg_gt == bg_ai else 0
            adps.append(adp); m_all += m
            if a0_gt >= 1.0:
                ge1_dp.append(adp); m_ge1 += m
            else:
                lt1_dp.append(adp); m_lt1 += m
        per_seed_sk2b[sd] = {
            "med_dpac": float(np.median(adps)), "mean_dpac": float(np.mean(adps)), "match": m_all,
            "ge1_med": float(np.median(ge1_dp)), "ge1_mean": float(np.mean(ge1_dp)), "ge1_match": m_ge1,
            "lt1_med": float(np.median(lt1_dp)), "lt1_mean": float(np.mean(lt1_dp)), "lt1_match": m_lt1,
        }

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

    all_dp = [float(r["abs_delta_pac_pp"]) for r in sk2b_rows]
    all_m = sum(1 for r in sk2b_rows if r["match"] == "True")
    ge1_dp = [float(r["abs_delta_pac_pp"]) for r in sk2b_rows if r["low_baseline"] != "True"]
    ge1_m = sum(1 for r in sk2b_rows if r["low_baseline"] != "True" and r["match"] == "True")
    lt1_dp = [float(r["abs_delta_pac_pp"]) for r in sk2b_rows if r["low_baseline"] == "True"]
    lt1_m = sum(1 for r in sk2b_rows if r["low_baseline"] == "True" and r["match"] == "True")

    lines.append("\n## 2. SK-2b — Galat PAC dan Kecocokan Status Tren (19 Pasangan Kunjungan)\n")
    lines.append("| Kelompok Pasangan | Med \\|ΔPAC\\| (s123) | Mean \\|ΔPAC\\| (s123) | Cocok Tren (s123) | Med \\|ΔPAC\\| (3-seed) | Mean \\|ΔPAC\\| (3-seed) | Cocok Tren (3-seed) |")
    lines.append("|:------------------|---------------------:|----------------------:|------------------:|-----------------------:|-----------------------:|--------------------:|")
    lines.append(f"| `Semua (n=19)` | {np.median(all_dp):.2f} pp | {np.mean(all_dp):.2f} pp | {all_m}/19 ({all_m/19*100:.1f}%) | {_fmt_ms([per_seed_sk2b[s]['med_dpac'] for s in SEEDS], 2)} pp | {_fmt_ms([per_seed_sk2b[s]['mean_dpac'] for s in SEEDS], 2)} pp | {_fmt_ms([per_seed_sk2b[s]['match'] for s in SEEDS], 2)}/19 |")
    lines.append(f"| `A0_GT >= 1% (n=15)` | {np.median(ge1_dp):.2f} pp | {np.mean(ge1_dp):.2f} pp | {ge1_m}/15 ({ge1_m/15*100:.1f}%) | {_fmt_ms([per_seed_sk2b[s]['ge1_med'] for s in SEEDS], 2)} pp | {_fmt_ms([per_seed_sk2b[s]['ge1_mean'] for s in SEEDS], 2)} pp | {_fmt_ms([per_seed_sk2b[s]['ge1_match'] for s in SEEDS], 2)}/15 |")
    lines.append(f"| `A0_GT < 1% (n=4)` | {np.median(lt1_dp):.2f} pp | {np.mean(lt1_dp):.2f} pp | {lt1_m}/4 ({lt1_m/4*100:.1f}%) | {_fmt_ms([per_seed_sk2b[s]['lt1_med'] for s in SEEDS], 2)} pp | {_fmt_ms([per_seed_sk2b[s]['lt1_mean'] for s in SEEDS], 2)} pp | {_fmt_ms([per_seed_sk2b[s]['lt1_match'] for s in SEEDS], 2)}/4 |")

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
            lines.append(f"| `{m['patient_id']}` | `{m['pair_id']}` | {float(m['a0_gt_pct']):.2f} | {float(m['at_gt_pct']):.2f} | {float(m['a0_ai_pct']):.2f} | {float(m['at_ai_pct']):.2f} | {float(m['pac_gt_pct']):+.2f} | {float(m['pac_ai_pct']):+.2f} | `{m['badge_gt']}` | `{m['badge_ai']}` |")
    else:
        lines.append("Tidak ada ketidakcocokan status tren pada `seed 123` (19/19 cocok!).")

    lines.append("\n## 3. SK-2c — Sensitivitas Variasi Skala Foto (`k = 0,7`–`1,3`, `seed 123`)\n")
    lines.append("### Tabel C1 — Segmentasi per Faktor Skala (Luka Terpotong Dikeluarkan)\n")
    lines.append("| k | n_valid (keluar) | Mean Dice | Median RAE | Mean RAE |")
    lines.append("|--:|:----------------:|----------:|-----------:|---------:|")
    for k in K_FACTORS:
        val = [r for r in sk2c_img_rows if float(r["k"]) == k and r["clipped"] != "True"]
        ex = 27 - len(val)
        raes = [float(r["rae"]) for r in val if r["rae"] != ""]
        lines.append(f"| {k:.1f} | {len(val)} ({ex}) | {np.mean([float(r['dice']) for r in val]):.4f} | {np.median(raes):.4f} | {np.mean(raes):.4f} |")

    lines.append("\n### Tabel C2 — Efek Skala ke PAC (Semua Pasangan Valid)\n")
    lines.append("| k | n_pair (keluar) | Med \\|ΔPAC vs GT(1)\\| | Med \\|ΔPAC vs semu_AI\\| | Med \\|ΔPAC vs semu_GT\\| | Berubah Tren |")
    lines.append("|--:|:---------------:|----------------------:|------------------------:|------------------------:|-------------:|")
    for k in K_FACTORS:
        sub = [r for r in sk2c_pair_rows if float(r["k"]) == k]
        fl = sum(1 for r in sub if r["trend_flipped"] == "True")
        lines.append(
            f"| {k:.1f} | {len(sub)} ({19 - len(sub)}) "
            f"| {np.median([float(r['abs_dpac_vs_gt1']) for r in sub]):.2f} pp "
            f"| {np.median([float(r['abs_dpac_vs_semu_ai']) for r in sub]):.2f} pp "
            f"| {np.median([float(r['abs_dpac_vs_semu_gt']) for r in sub]):.2f} pp | {fl}/{len(sub)} |"
        )

    lines.append("\n### Tabel C3 — Subset `A0_GT >= 1%` pada SK-2c\n")
    lines.append("| k | n_pair | Med \\|ΔPAC vs GT(1)\\| | Med \\|ΔPAC vs semu_AI\\| | Berubah Tren |")
    lines.append("|--:|-------:|----------------------:|------------------------:|-------------:|")
    for k in K_FACTORS:
        sub = [r for r in sk2c_pair_rows if float(r["k"]) == k and r["a0_gt_ge_1"] == "True"]
        fl = sum(1 for r in sub if r["trend_flipped"] == "True")
        lines.append(
            f"| {k:.1f} | {len(sub)} "
            f"| {np.median([float(r['abs_dpac_vs_gt1']) for r in sub]):.2f} pp "
            f"| {np.median([float(r['abs_dpac_vs_semu_ai']) for r in sub]):.2f} pp | {fl}/{len(sub)} |"
        )

    lines.append("\n## 4. SK-2d — Kalibrasi Penggaris Dua Titik (`Patient_15, 17, 18`, `seed 123`)\n")
    lines.append("### Luas Per Citra (`%` dan `cm²`, GT vs AI `seed 123`)\n")
    lines.append("| Citra | Dice | Luas GT (%) | Luas AI (%) | RAE (%) | Luas GT (cm²) | Luas AI (cm²) | RAE (cm²) |")
    lines.append("|:------|-----:|------------:|------------:|--------:|--------------:|--------------:|----------:|")
    for r in cal_img_rows:
        lines.append(f"| `{r['image_id']}` | {r['dice']:.4f} | {r['a_gt_pct']:.2f}% | {r['a_ai_pct']:.2f}% | {r['rae_pct']:.4f} | {r['a_gt_cm2']:.2f} | {r['a_ai_cm2']:.2f} | {r['rae_cm2']:.4f} |")

    lines.append("\n### Luas Relatif (`%`) vs Terkalibrasi (`cm²`) per Pasangan\n")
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
    print(f"DONE! Wrote {summary_path}")


if __name__ == "__main__":
    main()
