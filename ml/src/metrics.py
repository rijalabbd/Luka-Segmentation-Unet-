from typing import Dict

import numpy as np
import torch


def calculate_metrics(
    preds_bin: torch.Tensor,
    targets: torch.Tensor,
    smooth: float = 1e-5,
) -> Dict[str, float]:
    """Compute Dice, IoU, Precision, Recall, and confusion counts on binary tensors."""
    preds_flat = preds_bin.contiguous().view(-1).float()
    targets_flat = targets.contiguous().view(-1).float()

    tp = (preds_flat * targets_flat).sum().item()
    fp = (preds_flat * (1.0 - targets_flat)).sum().item()
    fn = ((1.0 - preds_flat) * targets_flat).sum().item()
    tn = ((1.0 - preds_flat) * (1.0 - targets_flat)).sum().item()

    dice = (2.0 * tp + smooth) / (2.0 * tp + fp + fn + smooth)
    iou = (tp + smooth) / (tp + fp + fn + smooth)
    precision = (tp + smooth) / (tp + fp + smooth)
    recall = (tp + smooth) / (tp + fn + smooth)

    return {
        "dice": dice,
        "iou": iou,
        "precision": precision,
        "recall": recall,
        "tp": tp,
        "fp": fp,
        "fn": fn,
        "tn": tn,
    }


def compute_area_metrics(pred_np: np.ndarray, gt_np: np.ndarray) -> Dict[str, float]:
    """Compute pixel areas, percentage areas, and Relative Area Error (RAE)."""
    total_pixels = gt_np.size
    gt_pixels = int(np.count_nonzero(gt_np > 0))
    pred_pixels = int(np.count_nonzero(pred_np > 0))
    area_error = abs(pred_pixels - gt_pixels)
    return {
        "gt_wound_pixels": gt_pixels,
        "gt_area_pct": (gt_pixels / total_pixels) * 100.0,
        "pred_wound_pixels": pred_pixels,
        "pred_area_pct": (pred_pixels / total_pixels) * 100.0,
        "area_error_pixels": area_error,
        "relative_area_error": area_error / max(gt_pixels, 1),
    }
