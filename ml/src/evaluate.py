import argparse
import csv
import json
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import torch
import torch.nn as nn
from torch.utils.data import DataLoader

from data import get_dataloaders
from metrics import calculate_metrics, compute_area_metrics
from models import build_model

CSV_COLUMNS = [
    "patient_id",
    "time_point",
    "image_id",
    "dice",
    "iou",
    "precision",
    "recall",
    "gt_wound_pixels",
    "gt_area_pct",
    "pred_wound_pixels",
    "pred_area_pct",
    "area_error_pixels",
    "relative_area_error",
    "latency_ms",
    "image_path",
    "mask_path",
]


def evaluate_model(
    model: nn.Module,
    loader: DataLoader,
    device: torch.device,
    results_csv_path: Optional[Path] = None,
    threshold: float = 0.5,
) -> Tuple[Dict[str, Any], List[Dict[str, Any]]]:
    """Evaluate a trained model on test_loader strictly once."""
    model.eval()
    rows: List[Dict[str, Any]] = []
    latencies: List[float] = []

    with torch.no_grad():
        for images, masks, meta in loader:
            images = images.to(device)
            masks = masks.to(device)
            for i in range(images.size(0)):
                single_img = images[i : i + 1]
                single_mask = masks[i : i + 1]
                if device.type == "cuda":
                    torch.cuda.synchronize()
                t0 = time.perf_counter()
                logits = model(single_img)
                if device.type == "cuda":
                    torch.cuda.synchronize()
                latency_ms = (time.perf_counter() - t0) * 1000.0
                latencies.append(latency_ms)

                pred_bin = (torch.sigmoid(logits) >= threshold).float()
                seg = calculate_metrics(pred_bin[0, 0], single_mask[0, 0])
                area = compute_area_metrics(
                    pred_bin[0, 0].cpu().numpy(), single_mask[0, 0].cpu().numpy()
                )
                rows.append(
                    {
                        "patient_id": meta["patient_id"][i],
                        "time_point": meta["time_point"][i],
                        "image_id": meta["image_id"][i],
                        "dice": seg["dice"],
                        "iou": seg["iou"],
                        "precision": seg["precision"],
                        "recall": seg["recall"],
                        **area,
                        "latency_ms": latency_ms,
                        "image_path": meta["image_path"][i],
                        "mask_path": meta["mask_path"][i],
                    }
                )

    summary = {
        "test_samples": len(rows),
        "mean_dice": float(np.mean([r["dice"] for r in rows])),
        "std_dice": float(np.std([r["dice"] for r in rows])),
        "median_dice": float(np.median([r["dice"] for r in rows])),
        "mean_iou": float(np.mean([r["iou"] for r in rows])),
        "std_iou": float(np.std([r["iou"] for r in rows])),
        "median_iou": float(np.median([r["iou"] for r in rows])),
        "mean_precision": float(np.mean([r["precision"] for r in rows])),
        "std_precision": float(np.std([r["precision"] for r in rows])),
        "mean_recall": float(np.mean([r["recall"] for r in rows])),
        "std_recall": float(np.std([r["recall"] for r in rows])),
        "mean_relative_area_error": float(
            np.mean([r["relative_area_error"] for r in rows])
        ),
        "median_relative_area_error": float(
            np.median([r["relative_area_error"] for r in rows])
        ),
        "mean_inference_time_ms": float(np.mean(latencies)),
        "median_inference_time_ms": float(np.median(latencies)),
    }

    if results_csv_path is not None:
        out_path = Path(results_csv_path)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        with open(out_path, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=CSV_COLUMNS)
            writer.writeheader()
            writer.writerows(rows)

    return summary, rows


def main() -> None:
    parser = argparse.ArgumentParser(description="Evaluate saved wound segmentation weights.")
    parser.add_argument("--checkpoint", type=Path, required=True)
    parser.add_argument(
        "--arch",
        required=True,
        choices=["unet_scratch", "resnet34_random", "resnet34_pretrained"],
    )
    parser.add_argument("--norm", required=True, choices=["zero_one", "imagenet"])
    parser.add_argument("--split", default="v2", choices=["v2", "v1"])
    parser.add_argument("--split-file", type=Path, default=None)
    parser.add_argument("--v1-metadata", type=Path, default=None)
    parser.add_argument(
        "--dataset-dir",
        type=Path,
        default=Path(r"C:\kuliah\projek akhir\luka proto\dataset"),
    )
    parser.add_argument("--out-csv", type=Path, default=None)
    parser.add_argument("--out-json", type=Path, default=None)
    args = parser.parse_args()

    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    _, _, test_loader, _ = get_dataloaders(
        dataset_dir=args.dataset_dir,
        batch_size=8,
        normalization=args.norm,
        split=args.split,
        split_file=args.split_file,
        v1_metadata_csv=args.v1_metadata,
        use_augmentation=False,
    )
    model = build_model(args.arch).to(device)
    payload = torch.load(args.checkpoint, map_location=device, weights_only=True)
    state_dict = (
        payload["model_state_dict"]
        if isinstance(payload, dict) and "model_state_dict" in payload
        else payload
    )
    model.load_state_dict(state_dict)

    summary, _ = evaluate_model(model, test_loader, device, results_csv_path=args.out_csv)
    if args.out_json is not None:
        args.out_json.parent.mkdir(parents=True, exist_ok=True)
        args.out_json.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
