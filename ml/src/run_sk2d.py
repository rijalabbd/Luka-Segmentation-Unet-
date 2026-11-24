import argparse
import csv
import hashlib
import json
import math
from pathlib import Path
import shutil
import subprocess
import sys
from types import SimpleNamespace
from typing import Any, Dict, List, Optional, Sequence, Tuple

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
from run_sk2c import (
    CANVAS_PX,
    DEFAULT_DATASET_DIR,
    DEFAULT_EXP_DIR,
    FIG_DIR,
    OUT_DIR,
    PRIMARY_SEED,
    THRESHOLD,
    _warp_sample,
    _write_csv,
)

DEFAULT_CALIB_CSV = OUT_DIR / "sk2d_calibration_points.csv"
TARGET_IDS = ["P15T_1", "P15T_2", "P17T_1", "P17T_2", "P18T_1", "P18T_2"]
SIM_K_FACTORS = [0.8, 0.9, 1.1, 1.2]
RATIO_RANGE = (0.87, 1.15)
ZOOM_PAD_PX = 80.0
JITTER_SIGMAS = (1.0, 2.0)

_SUBPROC_CODE = """
import json, sys
from types import SimpleNamespace
sys.path.insert(0, sys.argv[1])
from app.services.calibration import CalibrationValidationError, compute_and_validate_calibration
from app.services.pac import calculate_relative_area, evaluate_visit_longitudinal

payload = json.loads(sys.stdin.read())
cal_out = []
for c in payload.get("calibrations", []):
    try:
        r = compute_and_validate_calibration(**c)
        cal_out.append({"ok": True, "delta_px": r.delta_px, "scale_cm_per_px": r.scale_cm_per_px, "area_cm2": r.area_cm2})
    except CalibrationValidationError as e:
        cal_out.append({"ok": False, "error": str(e)})

rel_out = [calculate_relative_area(n) for n in payload.get("relative_counts", [])]

lon_out = []
for p in payload.get("longitudinal", []):
    v0 = SimpleNamespace(area_pct=p["a0_pct"], measure_mode=p["m0"], area_cm2=p["a0_cm2"])
    v1 = SimpleNamespace(area_pct=p["at_pct"], measure_mode=p["mt"], area_cm2=p["at_cm2"])
    res = evaluate_visit_longitudinal(v0, v1)
    lon_out.append({
        "pac_basis": res.pac_basis,
        "a0": res.a0,
        "at": res.at,
        "delta_area": res.delta_area,
        "pac": res.pac,
        "pac_rel": res.pac_rel,
        "pac_cm2": res.pac_cm2,
        "badge": res.badge,
        "trend_status": res.trend_status,
        "warnings": res.warnings,
    })

print(json.dumps({"calibrations": cal_out, "relative_areas": rel_out, "longitudinal": lon_out}))
"""


class BackendBridge:
    """Calls real backend/app/services/{calibration,pac}.py functions directly or via batched Python bridge."""

    def __init__(self, backend_dir: Path) -> None:
        self.backend_dir = str(backend_dir)
        self._direct: Optional[Tuple[Any, Any, Any, Any]] = None
        try:
            if self.backend_dir not in sys.path:
                sys.path.insert(0, self.backend_dir)
            from app.services.calibration import CalibrationValidationError, compute_and_validate_calibration
            from app.services.pac import calculate_relative_area, evaluate_visit_longitudinal

            self._direct = (
                CalibrationValidationError,
                compute_and_validate_calibration,
                calculate_relative_area,
                evaluate_visit_longitudinal,
            )
        except ImportError:
            self._py = shutil.which("python")
            if not self._py:
                raise RuntimeError("System python executable not found for backend bridge.")

    def run_batch(
        self,
        calibrations: Sequence[Dict[str, Any]] = (),
        relative_counts: Sequence[int] = (),
        longitudinal: Sequence[Dict[str, Any]] = (),
    ) -> Dict[str, List[Any]]:
        if self._direct is not None:
            cal_err, cal_fn, rel_fn, lon_fn = self._direct
            cal_out = []
            for c in calibrations:
                try:
                    r = cal_fn(**c)
                    cal_out.append({"ok": True, "delta_px": r.delta_px, "scale_cm_per_px": r.scale_cm_per_px, "area_cm2": r.area_cm2})
                except cal_err as e:
                    cal_out.append({"ok": False, "error": str(e)})
            rel_out = [rel_fn(n) for n in relative_counts]
            lon_out = []
            for p in longitudinal:
                v0 = SimpleNamespace(area_pct=p["a0_pct"], measure_mode=p["m0"], area_cm2=p["a0_cm2"])
                v1 = SimpleNamespace(area_pct=p["at_pct"], measure_mode=p["mt"], area_cm2=p["at_cm2"])
                res = lon_fn(v0, v1)
                lon_out.append({
                    "pac_basis": res.pac_basis,
                    "a0": res.a0,
                    "at": res.at,
                    "delta_area": res.delta_area,
                    "pac": res.pac,
                    "pac_rel": res.pac_rel,
                    "pac_cm2": res.pac_cm2,
                    "badge": res.badge,
                    "trend_status": res.trend_status,
                    "warnings": res.warnings,
                })
            return {"calibrations": cal_out, "relative_areas": rel_out, "longitudinal": lon_out}

        payload = json.dumps({
            "calibrations": list(calibrations),
            "relative_counts": [int(n) for n in relative_counts],
            "longitudinal": list(longitudinal),
        })
        proc = subprocess.run(
            [self._py, "-c", _SUBPROC_CODE, self.backend_dir],
            input=payload,
            text=True,
            capture_output=True,
            check=True,
        )
        return json.loads(proc.stdout)


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _load_calib_points(calib_csv: Path) -> Dict[str, Dict[str, float]]:
    with open(calib_csv, "r", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    out: Dict[str, Dict[str, float]] = {}
    for r in rows:
        out[r["citra"]] = {
            "x1": float(r["x1"]),
            "y1": float(r["y1"]),
            "x2": float(r["x2"]),
            "y2": float(r["y2"]),
            "jarak_cm": float(r["jarak_cm"]),
        }
    assert list(out.keys()) == TARGET_IDS, f"Expected {TARGET_IDS}, got {list(out.keys())}"
    return out


def _load_seed2024_model(exp_dir: Path, device: torch.device) -> torch.nn.Module:
    ckpt = exp_dir / f"resnet34_pretrained_zero_one_seed{PRIMARY_SEED}" / "best_weights.pth"
    model = build_model("resnet34_random").to(device)
    model.load_state_dict(torch.load(ckpt, map_location=device, weights_only=True), strict=True)
    model.eval()
    return model


def _infer_sample(
    model: torch.nn.Module,
    preprocessor: WoundPreprocessor,
    device: torch.device,
    img_rgb: np.ndarray,
    mask_u8: np.ndarray,
) -> Dict[str, Any]:
    img_t = preprocessor.preprocess_image(Image.fromarray(img_rgb)).unsqueeze(0).to(device)
    mask_t = preprocessor.preprocess_mask(Image.fromarray(mask_u8)).unsqueeze(0).to(device)
    with torch.no_grad():
        pred_t = (torch.sigmoid(model(img_t)) >= THRESHOLD).float()
    seg = calculate_metrics(pred_t[0, 0], mask_t[0, 0])
    gt_px = int(torch.count_nonzero(mask_t[0, 0] > 0).item())
    ai_px = int(torch.count_nonzero(pred_t[0, 0] > 0).item())
    return {"gt_px": gt_px, "ai_px": ai_px, "dice": seg["dice"]}


def _verify_parity_against_sk2c(
    exp_dir: Path,
    infer_map: Dict[Tuple[float, str], Dict[str, Any]],
) -> None:
    sk2c_csv = exp_dir / "sk2" / "sk2c_per_image.csv"
    if not sk2c_csv.is_file():
        return
    with open(sk2c_csv, "r", encoding="utf-8") as f:
        ref = {
            (float(r["k"]), r["image_id"]): (int(r["gt_wound_pixels"]), int(r["pred_wound_pixels"]))
            for r in csv.DictReader(f)
            if int(r["seed"]) == PRIMARY_SEED
        }
    for (k, iid), vals in infer_map.items():
        if (k, iid) in ref:
            ref_gt, ref_ai = ref[(k, iid)]
            assert vals["gt_px"] == ref_gt, f"GT mismatch {iid} k={k}: {vals['gt_px']} != {ref_gt}"
            assert vals["ai_px"] == ref_ai, f"AI mismatch {iid} k={k}: {vals['ai_px']} != {ref_ai}"


def _render_calib_zoom(
    out_path: Path,
    img_rgb: np.ndarray,
    cal: Dict[str, float],
    delta_px: float,
    px_per_cm: float,
    image_id: str,
) -> None:
    h, w = img_rgb.shape[:2]
    x1, y1, x2, y2, cm = cal["x1"], cal["y1"], cal["x2"], cal["y2"], cal["jarak_cm"]
    x_lo = max(0.0, min(x1, x2) - ZOOM_PAD_PX)
    x_hi = min(float(w), max(x1, x2) + ZOOM_PAD_PX)
    y_lo = max(0.0, min(y1, y2) - ZOOM_PAD_PX)
    y_hi = min(float(h), max(y1, y2) + ZOOM_PAD_PX)

    fig, ax = plt.subplots(figsize=(6.4, 5.0), dpi=150)
    ax.imshow(img_rgb)
    ax.plot([x1, x2], [y1, y2], color="#ffe600", linewidth=2.2, zorder=3)
    ax.scatter([x1, x2], [y1, y2], s=65, c=["#ff2a2a", "#00e640"], edgecolors="white", linewidths=1.2, zorder=4)
    ax.annotate("P1", (x1, y1), xytext=(0, -10), textcoords="offset points", ha="center", color="white",
                fontsize=9, fontweight="bold", bbox=dict(boxstyle="round,pad=0.15", fc="#b30000", ec="none", alpha=0.85))
    ax.annotate("P2", (x2, y2), xytext=(0, -10), textcoords="offset points", ha="center", color="white",
                fontsize=9, fontweight="bold", bbox=dict(boxstyle="round,pad=0.15", fc="#007a22", ec="none", alpha=0.85))
    ax.set_xlim(x_lo - 0.5, x_hi - 0.5)
    ax.set_ylim(y_hi - 0.5, y_lo - 0.5)
    ax.grid(color="white", alpha=0.25, linewidth=0.5)
    ax.set_xlabel("X (px asli)")
    ax.set_ylabel("Y (px asli)")
    ax.set_title(
        f"{image_id} ({w}x{h}) | jarak={cm:g} cm | Δpx={delta_px:.2f} px | {px_per_cm:.2f} px/cm",
        fontsize=10.5,
        fontweight="bold",
    )
    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_path, bbox_inches="tight")
    plt.close(fig)


def _cal_req(cal: Dict[str, float], w: int, h: int, n_px: int, pts: Optional[Tuple[float, float, float, float]] = None) -> Dict[str, Any]:
    x1, y1, x2, y2 = pts if pts is not None else (cal["x1"], cal["y1"], cal["x2"], cal["y2"])
    return {
        "x1": float(x1), "y1": float(y1), "x2": float(x2), "y2": float(y2),
        "length_cm": float(cal["jarak_cm"]),
        "width_px": int(w), "height_px": int(h), "n_wound_px": int(n_px),
    }


def _lon_req(a0_pct: float, m0: str, a0_cm2: Optional[float], at_pct: float, mt: str, at_cm2: Optional[float]) -> Dict[str, Any]:
    return {"a0_pct": a0_pct, "m0": m0, "a0_cm2": a0_cm2, "at_pct": at_pct, "mt": mt, "at_cm2": at_cm2}


def _outside_ratio(val: float) -> bool:
    return val < RATIO_RANGE[0] or val > RATIO_RANGE[1]


def run_sk2d(
    dataset_dir: Path,
    exp_dir: Path,
    calib_csv: Path,
    jitter_draws: int,
    jitter_seed: int,
) -> None:
    calib_sha_before = _sha256(calib_csv)
    calib_pts = _load_calib_points(calib_csv)

    _, _, test_samples, _ = load_split_samples(dataset_dir=dataset_dir, split="v2", split_file=DEFAULT_SPLIT_V2)
    sample_by_id = {s["image_id"]: s for s in test_samples if s["image_id"] in TARGET_IDS}
    assert sorted(sample_by_id) == sorted(TARGET_IDS)

    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    model = _load_seed2024_model(exp_dir, device)
    preprocessor = WoundPreprocessor(image_size=256, normalization="zero_one")
    bridge = BackendBridge(REPO_ROOT / "backend")

    orig_cache: Dict[str, Tuple[np.ndarray, np.ndarray]] = {}
    infer_k1: Dict[str, Dict[str, Any]] = {}
    parity_check: Dict[Tuple[float, str], Dict[str, Any]] = {}

    for iid in TARGET_IDS:
        s = sample_by_id[iid]
        img_rgb = np.array(Image.open(s["image_path"]).convert("RGB"))
        mask_u8 = (np.array(Image.open(s["mask_path"]).convert("L")) > 127).astype(np.uint8) * 255
        orig_cache[iid] = (img_rgb, mask_u8)
        infer_k1[iid] = _infer_sample(model, preprocessor, device, img_rgb, mask_u8)
        parity_check[(1.0, iid)] = infer_k1[iid]

    # Batch B1 backend calls (GT and AI for all 6 images)
    rel_counts = [infer_k1[iid][k] for iid in TARGET_IDS for k in ("gt_px", "ai_px")]
    cal_reqs = [
        _cal_req(calib_pts[iid], orig_cache[iid][0].shape[1], orig_cache[iid][0].shape[0], infer_k1[iid][k])
        for iid in TARGET_IDS
        for k in ("gt_px", "ai_px")
    ]
    b1_res = bridge.run_batch(calibrations=cal_reqs, relative_counts=rel_counts)

    img_rows: List[Dict[str, Any]] = []
    by_img: Dict[str, Dict[str, Any]] = {}
    for idx, iid in enumerate(TARGET_IDS):
        img_rgb, _ = orig_cache[iid]
        h, w = img_rgb.shape[:2]
        cal_in = calib_pts[iid]
        gt_rel, ai_rel = b1_res["relative_areas"][2 * idx], b1_res["relative_areas"][2 * idx + 1]
        gt_cal, ai_cal = b1_res["calibrations"][2 * idx], b1_res["calibrations"][2 * idx + 1]
        assert gt_cal["ok"] and ai_cal["ok"], f"Calibration failed on {iid}: {gt_cal} / {ai_cal}"

        px_per_cm = gt_cal["delta_px"] / cal_in["jarak_cm"]
        _render_calib_zoom(
            FIG_DIR / f"sk2d_check_{iid}.png", img_rgb, cal_in, gt_cal["delta_px"], px_per_cm, iid
        )
        gt_cm2, ai_cm2 = gt_cal["area_cm2"], ai_cal["area_cm2"]
        rae_pct = abs(ai_rel - gt_rel) / max(gt_rel, 1e-12)
        rae_cm2 = abs(ai_cm2 - gt_cm2) / max(gt_cm2, 1e-12)

        row = {
            "patient_id": sample_by_id[iid]["patient_id"],
            "time_point": sample_by_id[iid]["time_point"],
            "image_id": iid,
            "width_px": w,
            "height_px": h,
            "x1": cal_in["x1"],
            "y1": cal_in["y1"],
            "x2": cal_in["x2"],
            "y2": cal_in["y2"],
            "jarak_cm": cal_in["jarak_cm"],
            "delta_px": gt_cal["delta_px"],
            "scale_cm_per_px": gt_cal["scale_cm_per_px"],
            "px_per_cm": round(px_per_cm, 4),
            "gt_wound_pixels": infer_k1[iid]["gt_px"],
            "ai_wound_pixels": infer_k1[iid]["ai_px"],
            "dice": infer_k1[iid]["dice"],
            "gt_area_pct": gt_rel,
            "ai_area_pct": ai_rel,
            "rae_pct": rae_pct,
            "gt_area_cm2": gt_cm2,
            "ai_area_cm2": ai_cm2,
            "rae_cm2": rae_cm2,
        }
        img_rows.append(row)
        by_img[iid] = row

    # Part B2: 3 longitudinal pairs via real evaluate_visit_longitudinal
    patients = ["Patient_15", "Patient_17", "Patient_18"]
    b2_lon_reqs = []
    for p in patients:
        pfx = f"P{p.split('_')[1]}"
        t1, t2 = by_img[f"{pfx}T_1"], by_img[f"{pfx}T_2"]
        b2_lon_reqs.extend([
            _lon_req(t1["gt_area_pct"], "relative", None, t2["gt_area_pct"], "relative", None),
            _lon_req(t1["ai_area_pct"], "relative", None, t2["ai_area_pct"], "relative", None),
            _lon_req(t1["gt_area_pct"], "calibrated", t1["gt_area_cm2"], t2["gt_area_pct"], "calibrated", t2["gt_area_cm2"]),
            _lon_req(t1["ai_area_pct"], "calibrated", t1["ai_area_cm2"], t2["ai_area_pct"], "calibrated", t2["ai_area_cm2"]),
        ])
    b2_lon_res = bridge.run_batch(longitudinal=b2_lon_reqs)["longitudinal"]

    pair_rows: List[Dict[str, Any]] = []
    by_pair: Dict[str, Dict[str, Any]] = {}
    for i, p in enumerate(patients):
        pfx = f"P{p.split('_')[1]}"
        t1, t2 = by_img[f"{pfx}T_1"], by_img[f"{pfx}T_2"]
        gt_rel_res, ai_rel_res, gt_cm_res, ai_cm_res = b2_lon_res[4 * i : 4 * i + 4]

        ratio_raw = t2["px_per_cm"] / t1["px_per_cm"]
        res_geom = math.sqrt((t2["width_px"] * t2["height_px"]) / (t1["width_px"] * t1["height_px"]))
        res_diag = math.hypot(t2["width_px"], t2["height_px"]) / math.hypot(t1["width_px"], t1["height_px"])
        ratio_adj_geom = ratio_raw / res_geom
        ratio_adj_diag = ratio_raw / res_diag

        diff_rel = round(ai_rel_res["pac_rel"] - gt_rel_res["pac_rel"], 2)
        diff_cm2 = round(ai_cm_res["pac_cm2"] - gt_cm_res["pac_cm2"], 2)
        prow = {
            "patient_id": p,
            "t1_id": t1["image_id"],
            "t2_id": t2["image_id"],
            "res_t1": f"{t1['width_px']}x{t1['height_px']}",
            "res_t2": f"{t2['width_px']}x{t2['height_px']}",
            "px_per_cm_t1": t1["px_per_cm"],
            "px_per_cm_t2": t2["px_per_cm"],
            "px_cm_ratio_raw": round(ratio_raw, 4),
            "res_factor_geom": round(res_geom, 4),
            "px_cm_ratio_adj_geom": round(ratio_adj_geom, 4),
            "res_factor_diag": round(res_diag, 4),
            "px_cm_ratio_adj_diag": round(ratio_adj_diag, 4),
            "flagged_raw": _outside_ratio(ratio_raw),
            "flagged_adj": _outside_ratio(ratio_adj_geom),
            "a0_gt_pct": t1["gt_area_pct"],
            "at_gt_pct": t2["gt_area_pct"],
            "a0_ai_pct": t1["ai_area_pct"],
            "at_ai_pct": t2["ai_area_pct"],
            "a0_gt_cm2": t1["gt_area_cm2"],
            "at_gt_cm2": t2["gt_area_cm2"],
            "a0_ai_cm2": t1["ai_area_cm2"],
            "at_ai_cm2": t2["ai_area_cm2"],
            "pac_rel_gt": gt_rel_res["pac_rel"],
            "pac_rel_ai": ai_rel_res["pac_rel"],
            "diff_pac_rel_pp": diff_rel,
            "abs_diff_pac_rel_pp": abs(diff_rel),
            "trend_rel_gt": gt_rel_res["badge"],
            "trend_rel_ai": ai_rel_res["badge"],
            "match_rel_vs_gt_rel": ai_rel_res["badge"] == gt_rel_res["badge"],
            "pac_cm2_gt": gt_cm_res["pac_cm2"],
            "pac_cm2_ai": ai_cm_res["pac_cm2"],
            "diff_pac_cm2_pp": diff_cm2,
            "abs_diff_pac_cm2_pp": abs(diff_cm2),
            "trend_cm2_gt": gt_cm_res["badge"],
            "trend_cm2_ai": ai_cm_res["badge"],
            "match_cm2_vs_gt_cm2": ai_cm_res["badge"] == gt_cm_res["badge"],
            "match_rel_ai_vs_gt_cm2": ai_rel_res["badge"] == gt_cm_res["badge"],
        }
        pair_rows.append(prow)
        by_pair[p] = prow

    # Part B3: Distance simulation on T2 (k in {0.8, 0.9, 1.1, 1.2})
    sim_meta: List[Dict[str, Any]] = []
    sim_rel_counts: List[int] = []
    sim_cal_reqs: List[Dict[str, Any]] = []
    for k in SIM_K_FACTORS:
        for p in patients:
            pfx = f"P{p.split('_')[1]}"
            t2_id = f"{pfx}T_2"
            img_rgb, mask_u8 = orig_cache[t2_id]
            h, w = mask_u8.shape
            ys, xs = np.nonzero(mask_u8 > 0)
            cx, cy = float(xs.mean()), float(ys.mean())
            w_img, w_mask, gt_clipped = _warp_sample(img_rgb, mask_u8, k)
            inf = _infer_sample(model, preprocessor, device, w_img, w_mask)
            parity_check[(k, t2_id)] = inf

            cal_in = calib_pts[t2_id]
            nx1 = cx + k * (cal_in["x1"] - cx)
            ny1 = cy + k * (cal_in["y1"] - cy)
            nx2 = cx + k * (cal_in["x2"] - cx)
            ny2 = cy + k * (cal_in["y2"] - cy)
            dpx_new = math.hypot(nx2 - nx1, ny2 - ny1)
            dpx_old = math.hypot(cal_in["x2"] - cal_in["x1"], cal_in["y2"] - cal_in["y1"])
            assert abs((dpx_new / dpx_old) - k) < 1e-6, f"Ruler scale mismatch {t2_id} k={k}: {dpx_new}/{dpx_old}"

            ruler_oob = not (0.0 <= nx1 <= float(w) and 0.0 <= nx2 <= float(w) and 0.0 <= ny1 <= float(h) and 0.0 <= ny2 <= float(h))
            sim_meta.append({
                "k": k, "patient_id": p, "t1_id": f"{pfx}T_1", "t2_id": t2_id,
                "ai_px": inf["ai_px"], "nx1": nx1, "ny1": ny1, "nx2": nx2, "ny2": ny2,
                "delta_px_mapped": round(dpx_new, 4), "delta_px_ratio": round(dpx_new / dpx_old, 6),
                "gt_clipped": gt_clipped, "ruler_out_of_bounds": ruler_oob,
            })
            sim_rel_counts.append(inf["ai_px"])
            sim_cal_reqs.append(_cal_req(cal_in, w, h, inf["ai_px"], (nx1, ny1, nx2, ny2)))

    _verify_parity_against_sk2c(exp_dir, parity_check)
    b3_step1 = bridge.run_batch(calibrations=sim_cal_reqs, relative_counts=sim_rel_counts)

    b3_lon_reqs: List[Dict[str, Any]] = []
    b3_lon_idx: List[Tuple[int, int]] = []  # (row_idx_in_sim, optional_cm2_lon_idx)
    for idx, meta in enumerate(sim_meta):
        t1 = by_img[meta["t1_id"]]
        at_pct = b3_step1["relative_areas"][idx]
        cal_res = b3_step1["calibrations"][idx]
        rel_idx = len(b3_lon_reqs)
        b3_lon_reqs.append(_lon_req(t1["ai_area_pct"], "relative", None, at_pct, "relative", None))
        cm2_idx = -1
        if cal_res["ok"]:
            cm2_idx = len(b3_lon_reqs)
            b3_lon_reqs.append(_lon_req(t1["ai_area_pct"], "calibrated", t1["ai_area_cm2"], at_pct, "calibrated", cal_res["area_cm2"]))
        b3_lon_idx.append((rel_idx, cm2_idx))

    b3_lon_res = bridge.run_batch(longitudinal=b3_lon_reqs)["longitudinal"]
    sim_rows: List[Dict[str, Any]] = []
    for idx, meta in enumerate(sim_meta):
        p = meta["patient_id"]
        k1_pair = by_pair[p]
        at_pct = b3_step1["relative_areas"][idx]
        cal_res = b3_step1["calibrations"][idx]
        rel_idx, cm2_idx = b3_lon_idx[idx]
        rel_eval = b3_lon_res[rel_idx]
        cm2_eval = b3_lon_res[cm2_idx] if cm2_idx >= 0 else None

        reasons: List[str] = []
        if meta["gt_clipped"]:
            reasons.append("gt_clipped")
        if meta["ruler_out_of_bounds"]:
            reasons.append("ruler_out_of_bounds")
        if not cal_res["ok"] and not meta["ruler_out_of_bounds"]:
            reasons.append(f"calib_error:{cal_res['error']}")
        excluded = bool(reasons)

        pac_rel_k = rel_eval["pac_rel"]
        diff_rel_k1 = round(pac_rel_k - k1_pair["pac_rel_ai"], 2)
        pac_cm2_k = cm2_eval["pac_cm2"] if cm2_eval is not None else ""
        diff_cm2_k1 = round(pac_cm2_k - k1_pair["pac_cm2_ai"], 2) if cm2_eval is not None else ""

        sim_rows.append({
            "k": meta["k"],
            "patient_id": p,
            "t2_id": meta["t2_id"],
            "delta_px_mapped": meta["delta_px_mapped"],
            "delta_px_ratio": meta["delta_px_ratio"],
            "nx1": round(meta["nx1"], 2),
            "ny1": round(meta["ny1"], 2),
            "nx2": round(meta["nx2"], 2),
            "ny2": round(meta["ny2"], 2),
            "gt_clipped": meta["gt_clipped"],
            "ruler_out_of_bounds": meta["ruler_out_of_bounds"],
            "calib_ok": cal_res["ok"],
            "calib_error": "" if cal_res["ok"] else cal_res["error"],
            "excluded": excluded,
            "exclude_reason": ";".join(reasons),
            "a0_ai_pct": k1_pair["a0_ai_pct"],
            "at_ai_pct_k": at_pct,
            "a0_ai_cm2": k1_pair["a0_ai_cm2"],
            "at_ai_cm2_k": cal_res["area_cm2"] if cal_res["ok"] else "",
            "pac_rel_ai_k1": k1_pair["pac_rel_ai"],
            "pac_rel_ai_k": pac_rel_k,
            "diff_pac_rel_vs_k1_pp": diff_rel_k1,
            "trend_rel_ai_k1": k1_pair["trend_rel_ai"],
            "trend_rel_ai_k": rel_eval["badge"],
            "trend_rel_changed_vs_k1": rel_eval["badge"] != k1_pair["trend_rel_ai"],
            "pac_cm2_ai_k1": k1_pair["pac_cm2_ai"],
            "pac_cm2_ai_k": pac_cm2_k,
            "diff_pac_cm2_vs_k1_pp": diff_cm2_k1,
            "trend_cm2_ai_k1": k1_pair["trend_cm2_ai"],
            "trend_cm2_ai_k": cm2_eval["badge"] if cm2_eval is not None else "",
            "trend_cm2_changed_vs_k1": (cm2_eval["badge"] != k1_pair["trend_cm2_ai"]) if cm2_eval is not None else "",
        })

    # Part B4: Click jitter sensitivity (1000 draws x 2 sigmas x 3 patients, fixed AI mask)
    rng = np.random.default_rng(jitter_seed)
    jitter_cal_reqs: List[Dict[str, Any]] = []
    jitter_index: Dict[Tuple[float, str], Tuple[int, int]] = {}
    for sigma in JITTER_SIGMAS:
        for p in patients:
            pfx = f"P{p.split('_')[1]}"
            t1, t2 = by_img[f"{pfx}T_1"], by_img[f"{pfx}T_2"]
            c1, c2 = calib_pts[t1["image_id"]], calib_pts[t2["image_id"]]
            d1 = rng.normal(0.0, sigma, size=(jitter_draws, 4))
            d2 = rng.normal(0.0, sigma, size=(jitter_draws, 4))
            start_idx = len(jitter_cal_reqs)
            for row in d1:
                jitter_cal_reqs.append(_cal_req(c1, t1["width_px"], t1["height_px"], t1["ai_wound_pixels"], (c1["x1"] + row[0], c1["y1"] + row[1], c1["x2"] + row[2], c1["y2"] + row[3])))
            for row in d2:
                jitter_cal_reqs.append(_cal_req(c2, t2["width_px"], t2["height_px"], t2["ai_wound_pixels"], (c2["x1"] + row[0], c2["y1"] + row[1], c2["x2"] + row[2], c2["y2"] + row[3])))
            jitter_index[(sigma, p)] = (start_idx, start_idx + jitter_draws)

    jitter_cal_res = bridge.run_batch(calibrations=jitter_cal_reqs)["calibrations"]

    # Collect longitudinal requests for all jointly valid jitter pairs
    jitter_lon_reqs: List[Dict[str, Any]] = []
    jitter_lon_slices: Dict[Tuple[float, str], Tuple[int, int]] = {}
    for sigma in JITTER_SIGMAS:
        for p in patients:
            pfx = f"P{p.split('_')[1]}"
            t1, t2 = by_img[f"{pfx}T_1"], by_img[f"{pfx}T_2"]
            s1, s2 = jitter_index[(sigma, p)]
            l_start = len(jitter_lon_reqs)
            for i in range(jitter_draws):
                r1, r2 = jitter_cal_res[s1 + i], jitter_cal_res[s2 + i]
                if r1["ok"] and r2["ok"]:
                    jitter_lon_reqs.append(_lon_req(t1["ai_area_pct"], "calibrated", r1["area_cm2"], t2["ai_area_pct"], "calibrated", r2["area_cm2"]))
            jitter_lon_slices[(sigma, p)] = (l_start, len(jitter_lon_reqs))

    jitter_lon_res = bridge.run_batch(longitudinal=jitter_lon_reqs)["longitudinal"]

    jitter_rows: List[Dict[str, Any]] = []
    for sigma in JITTER_SIGMAS:
        for p in patients:
            pfx = f"P{p.split('_')[1]}"
            t1, t2 = by_img[f"{pfx}T_1"], by_img[f"{pfx}T_2"]
            k1_pair = by_pair[p]
            s1, s2 = jitter_index[(sigma, p)]
            r1_list = jitter_cal_res[s1 : s1 + jitter_draws]
            r2_list = jitter_cal_res[s2 : s2 + jitter_draws]

            t1_vals = [r["area_cm2"] for r in r1_list if r["ok"]]
            t2_vals = [r["area_cm2"] for r in r2_list if r["ok"]]
            rej_t1 = [r["error"] for r in r1_list if not r["ok"]]
            rej_t2 = [r["error"] for r in r2_list if not r["ok"]]
            rej_pair = sum(1 for a, b in zip(r1_list, r2_list) if not (a["ok"] and b["ok"]))

            l_start, l_end = jitter_lon_slices[(sigma, p)]
            pair_evals = jitter_lon_res[l_start:l_end]
            pac_vals = [e["pac_cm2"] for e in pair_evals]
            n_chg = sum(1 for e in pair_evals if e["badge"] != k1_pair["trend_cm2_ai"])

            q_t1 = np.percentile(t1_vals, [2.5, 50.0, 97.5])
            q_t2 = np.percentile(t2_vals, [2.5, 50.0, 97.5])
            q_pac = np.percentile(pac_vals, [2.5, 50.0, 97.5])
            reasons = sorted(set(rej_t1 + rej_t2))

            jitter_rows.append({
                "sigma_px": sigma,
                "seed": jitter_seed,
                "n_draws": jitter_draws,
                "patient_id": p,
                "t1_id": t1["image_id"],
                "t2_id": t2["image_id"],
                "n_valid_t1": len(t1_vals),
                "n_valid_t2": len(t2_vals),
                "n_valid_pair": len(pair_evals),
                "n_rejected_t1": len(rej_t1),
                "n_rejected_t2": len(rej_t2),
                "n_rejected_pair": rej_pair,
                "rejection_reasons": " | ".join(reasons),
                "baseline_area_cm2_t1": t1["ai_area_cm2"],
                "area_cm2_t1_p2_5": round(float(q_t1[0]), 2),
                "area_cm2_t1_median": round(float(q_t1[1]), 2),
                "area_cm2_t1_p97_5": round(float(q_t1[2]), 2),
                "baseline_area_cm2_t2": t2["ai_area_cm2"],
                "area_cm2_t2_p2_5": round(float(q_t2[0]), 2),
                "area_cm2_t2_median": round(float(q_t2[1]), 2),
                "area_cm2_t2_p97_5": round(float(q_t2[2]), 2),
                "baseline_pac_cm2": k1_pair["pac_cm2_ai"],
                "pac_cm2_p2_5": round(float(q_pac[0]), 2),
                "pac_cm2_median": round(float(q_pac[1]), 2),
                "pac_cm2_p97_5": round(float(q_pac[2]), 2),
                "n_trend_changed": n_chg,
            })

    _write_csv(OUT_DIR / "sk2d_per_image.csv", img_rows)
    _write_csv(OUT_DIR / "sk2d_per_pair.csv", pair_rows)
    _write_csv(OUT_DIR / "sk2d_simulasi_jarak.csv", sim_rows)
    _write_csv(OUT_DIR / "sk2d_jitter.csv", jitter_rows)
    _update_summary_md(OUT_DIR / "sk2_summary.md", img_rows, pair_rows, sim_rows, jitter_rows)
    assert _sha256(calib_csv) == calib_sha_before, "sk2d_calibration_points.csv was unexpectedly modified!"
    print("SK-2d complete (calibration CSV intact).")


def _update_summary_md(
    md_path: Path,
    img_rows: List[Dict[str, Any]],
    pair_rows: List[Dict[str, Any]],
    sim_rows: List[Dict[str, Any]],
    jitter_rows: List[Dict[str, Any]],
) -> None:
    existing = md_path.read_text(encoding="utf-8") if md_path.is_file() else ""
    head = existing.split("\n## SK-2d")[0].rstrip()
    tail = ""
    if "\n## Cek Tambahan SK-2c" in existing:
        tail = "\n\n---\n\n## Cek Tambahan SK-2c" + existing.split("\n## Cek Tambahan SK-2c", 1)[1].lstrip("\n")

    lines = [
        head,
        "",
        "---",
        "",
        "## SK-2d — Kalibrasi Penggaris & Perbandingan PAC Relatif vs `cm²` (`seed2024`, `n=3` Pasangan)",
        "",
        "- Logika kalibrasi dan PAC longitudinal diimpor langsung dari `backend/app/services/calibration.py` (`compute_and_validate_calibration`) dan `backend/app/services/pac.py` (`calculate_relative_area`, `evaluate_visit_longitudinal`).",
        "- Karena hanya `n=3` pasangan (`P15, P17, P18`), tidak dihitung *p-value*.",
        "",
        "### Bagian A — Verifikasi Titik Penggaris (`sk2d_check_<citra>.png`)",
        "",
        "| Citra | Resolusi (px) | Jarak (cm) | Δpx | px/cm | Figur Zoom |",
        "|:------|:-------------:|-----------:|----:|------:|:-----------|",
    ]
    for r in img_rows:
        lines.append(
            f"| `{r['image_id']}` | {r['width_px']}×{r['height_px']} | {r['jarak_cm']:g} | {r['delta_px']:.2f} | {r['px_per_cm']:.2f} | `sk2d_check_{r['image_id']}.png` |"
        )

    lines.extend([
        "",
        "| Pasien | Res T1 → T2 | px/cm T1 | px/cm T2 | Rasio T2/T1 (Mentah) | Faktor Res (`√(W·H)`) | Rasio T2/T1 (Disesuaikan) | Rasio Adj (`diag`) | Status Rentang `0.87–1.15` |",
        "|:-------|:------------:|---------:|---------:|---------------------:|----------------------:|--------------------------:|-------------------:|:---------------------------|",
    ])
    for r in pair_rows:
        flag_note = "**DITANDAI (di luar rentang)**" if r["flagged_adj"] else ("Dalam rentang (mentah <0.87 krn resolusi 0.75×)" if r["flagged_raw"] else "Dalam rentang")
        lines.append(
            f"| `{r['patient_id']}` | {r['res_t1']} → {r['res_t2']} | {r['px_per_cm_t1']:.2f} | {r['px_per_cm_t2']:.2f} | "
            f"{r['px_cm_ratio_raw']:.4f} | {r['res_factor_geom']:.4f} | {r['px_cm_ratio_adj_geom']:.4f} | {r['px_cm_ratio_adj_diag']:.4f} | {flag_note} |"
        )

    lines.extend([
        "",
        "### Bagian B1 — Luas Per Citra (`%` dan `cm²`, GT vs AI `seed2024`)",
        "",
        "| Citra | Dice | Luas GT (%) | Luas AI (%) | RAE (%) | Luas GT (cm²) | Luas AI (cm²) | RAE (cm²) |",
        "|:------|-----:|------------:|------------:|--------:|--------------:|--------------:|----------:|",
    ])
    for r in img_rows:
        lines.append(
            f"| `{r['image_id']}` | {r['dice']:.4f} | {r['gt_area_pct']:.2f}% | {r['ai_area_pct']:.2f}% | "
            f"{r['rae_pct']:.4f} | {r['gt_area_cm2']:.2f} | {r['ai_area_cm2']:.2f} | {r['rae_cm2']:.4f} |"
        )

    lines.extend([
        "",
        "### Bagian B2 — Perbandingan PAC & Status Tren Per Pasangan (`T1` vs `T2`)",
        "",
        "| Pasien | PAC Rel GT | PAC Rel AI | ΔPAC Rel | Tren Rel (GT / AI / Cocok) | PAC cm² GT | PAC cm² AI | ΔPAC cm² | Tren cm² (GT / AI / Cocok) |",
        "|:-------|-----------:|-----------:|---------:|:--------------------------:|-----------:|-----------:|---------:|:--------------------------:|",
    ])
    for r in pair_rows:
        m_rel = "Ya" if r["match_rel_vs_gt_rel"] else "Tidak"
        m_cm = "Ya" if r["match_cm2_vs_gt_cm2"] else "Tidak"
        lines.append(
            f"| `{r['patient_id']}` | {r['pac_rel_gt']:+.2f}% | {r['pac_rel_ai']:+.2f}% | {r['diff_pac_rel_pp']:+.2f} pp | "
            f"`{r['trend_rel_gt']}` / `{r['trend_rel_ai']}` / {m_rel} | "
            f"{r['pac_cm2_gt']:+.2f}% | {r['pac_cm2_ai']:+.2f}% | {r['diff_pac_cm2_pp']:+.2f} pp | "
            f"`{r['trend_cm2_gt']}` / `{r['trend_cm2_ai']}` / {m_cm} |"
        )

    lines.extend([
        "",
        "### Bagian B3 — Simulasi Perubahan Jarak Kamera Hanya pada `T2` (`k ∈ {0.8, 0.9, 1.1, 1.2}`)",
        "",
        "| k | Pasien | Δpx_k / Δpx_1 | Dikeluarkan (Alasan) | PAC Rel AI (Δ vs k=1) | Tren Rel | PAC cm² AI (Δ vs k=1) | Tren cm² |",
        "|--:|:-------|--------------:|:---------------------|----------------------:|:--------:|----------------------:|:--------:|",
    ])
    for r in sim_rows:
        exc = f"**Ya** (`{r['exclude_reason']}`)" if r["excluded"] else "Tidak"
        cm2_str = f"{r['pac_cm2_ai_k']:+.2f}% ({r['diff_pac_cm2_vs_k1_pp']:+.2f} pp)" if r["pac_cm2_ai_k"] != "" else "N/A (kalibrasi ditolak)"
        tr_cm = f"`{r['trend_cm2_ai_k']}`" if r["trend_cm2_ai_k"] != "" else "N/A"
        lines.append(
            f"| {r['k']:.1f} | `{r['patient_id']}` | {r['delta_px_ratio']:.4f} | {exc} | "
            f"{r['pac_rel_ai_k']:+.2f}% ({r['diff_pac_rel_vs_k1_pp']:+.2f} pp) | `{r['trend_rel_ai_k']}` | "
            f"{cm2_str} | {tr_cm} |"
        )

    lines.extend([
        "",
        "### Bagian B4 — Sensitivitas Klik Penggaris (Jitter Gaussian `1000` Draw, Masker AI Tetap)",
        "",
        "| σ (px) | Pasien | Ditolak Backend (T1 / T2 / Pair) | Luas T1 cm² Median (2.5–97.5%) | Luas T2 cm² Median (2.5–97.5%) | PAC cm² Median (2.5–97.5%) | Tren Berubah |",
        "|-------:|:-------|:--------------------------------:|-------------------------------:|-------------------------------:|---------------------------:|-------------:|",
    ])
    for r in jitter_rows:
        lines.append(
            f"| {r['sigma_px']:.1f} | `{r['patient_id']}` | {r['n_rejected_t1']} / {r['n_rejected_t2']} / {r['n_rejected_pair']} | "
            f"{r['area_cm2_t1_median']:.2f} ({r['area_cm2_t1_p2_5']:.2f}–{r['area_cm2_t1_p97_5']:.2f}) | "
            f"{r['area_cm2_t2_median']:.2f} ({r['area_cm2_t2_p2_5']:.2f}–{r['area_cm2_t2_p97_5']:.2f}) | "
            f"{r['pac_cm2_median']:+.2f}% ({r['pac_cm2_p2_5']:+.2f}–{r['pac_cm2_p97_5']:+.2f}%) | "
            f"{r['n_trend_changed']}/{r['n_valid_pair']} |"
        )

    md_path.write_text("\n".join(lines) + tail + "\n", encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description="Execute SK-2d calibration evaluation.")
    parser.add_argument("--dataset-dir", type=Path, default=DEFAULT_DATASET_DIR)
    parser.add_argument("--exp-dir", type=Path, default=DEFAULT_EXP_DIR)
    parser.add_argument("--calib-csv", type=Path, default=DEFAULT_CALIB_CSV)
    parser.add_argument("--jitter-draws", type=int, default=1000)
    parser.add_argument("--jitter-seed", type=int, default=2024)
    args = parser.parse_args()
    run_sk2d(args.dataset_dir, args.exp_dir, args.calib_csv, args.jitter_draws, args.jitter_seed)


if __name__ == "__main__":
    main()
