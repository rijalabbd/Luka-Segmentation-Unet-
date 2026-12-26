import argparse
import csv
import json
import random
import subprocess
import time
from pathlib import Path
from typing import Any, Dict, List, Tuple

import numpy as np
import torch
from torch.utils.data import DataLoader

from data import DEFAULT_SPLIT_V2, get_dataloaders
from evaluate import evaluate_model
from losses import BCEDiceLoss
from metrics import calculate_metrics
from models import build_model, count_parameters

DEFAULT_DATASET_DIR = Path(r"C:\kuliah\projek akhir\luka proto\dataset")
DEFAULT_V1_METADATA = Path(r"C:\kuliah\projek akhir\luka proto\outputs\patient_metadata.csv")
THRESHOLD = 0.5


def set_seed(seed: int) -> None:
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)
    if torch.cuda.is_available():
        torch.cuda.manual_seed_all(seed)
        torch.backends.cudnn.deterministic = True
        torch.backends.cudnn.benchmark = False


def get_driver_version() -> str:
    try:
        out = subprocess.check_output(
            ["nvidia-smi", "--query-gpu=driver_version", "--format=csv,noheader"],
            stderr=subprocess.DEVNULL,
            text=True,
            timeout=5,
        )
        return out.strip().splitlines()[0]
    except Exception:
        return "unknown"


def train_one_epoch(
    model: torch.nn.Module,
    loader: DataLoader,
    criterion: BCEDiceLoss,
    optimizer: torch.optim.Optimizer,
    scaler: torch.amp.GradScaler,
    device: torch.device,
    use_amp: bool,
) -> Tuple[float, float, float]:
    model.train()
    tot_loss = bce_sum = dice_sum = 0.0
    for images, masks, _ in loader:
        images = images.to(device)
        masks = masks.to(device)
        optimizer.zero_grad()
        with torch.amp.autocast(device_type="cuda", enabled=use_amp):
            logits = model(images)
            loss, bce_val, dice_val = criterion(logits, masks)
        if use_amp:
            scaler.scale(loss).backward()
            scaler.step(optimizer)
            scaler.update()
        else:
            loss.backward()
            optimizer.step()
        tot_loss += loss.item()
        bce_sum += bce_val.item()
        dice_sum += dice_val.item()
    n = max(len(loader), 1)
    return tot_loss / n, bce_sum / n, dice_sum / n


def validate(
    model: torch.nn.Module,
    loader: DataLoader,
    criterion: BCEDiceLoss,
    device: torch.device,
    use_amp: bool,
) -> Tuple[float, float, float]:
    model.eval()
    val_loss = dice_sum = iou_sum = 0.0
    samples = 0
    with torch.no_grad():
        for images, masks, _ in loader:
            images = images.to(device)
            masks = masks.to(device)
            with torch.amp.autocast(device_type="cuda", enabled=use_amp):
                logits = model(images)
                loss, _, _ = criterion(logits, masks)
            val_loss += loss.item()
            preds_bin = (torch.sigmoid(logits) >= THRESHOLD).float()
            for i in range(images.size(0)):
                m = calculate_metrics(preds_bin[i], masks[i])
                dice_sum += m["dice"]
                iou_sum += m["iou"]
                samples += 1
    n_samples = max(samples, 1)
    return val_loss / max(len(loader), 1), dice_sum / n_samples, iou_sum / n_samples


def _train_once(
    args: argparse.Namespace,
    batch_size: int,
    device: torch.device,
    out_dir: Path,
) -> Dict[str, Any]:
    set_seed(args.seed)
    use_amp = device.type == "cuda"
    if use_amp:
        torch.cuda.reset_peak_memory_stats(device)

    train_loader, val_loader, test_loader, data_meta = get_dataloaders(
        dataset_dir=args.dataset_dir,
        batch_size=batch_size,
        normalization=args.norm,
        split=args.split,
        split_file=args.split_file,
        v1_metadata_csv=args.v1_metadata,
        use_augmentation=True,
        limit_samples=args.limit_samples,
    )

    model = build_model(args.arch).to(device)
    param_count = count_parameters(model)
    criterion = BCEDiceLoss(bce_weight=1.0, dice_weight=1.0, smooth=1e-5)
    optimizer = torch.optim.AdamW(model.parameters(), lr=1e-3, weight_decay=1e-4)
    scheduler = torch.optim.lr_scheduler.ReduceLROnPlateau(
        optimizer, mode="max", factor=0.5, patience=5
    )
    scaler = torch.amp.GradScaler(device="cuda", enabled=use_amp)

    best_pth = out_dir / "best.pth"
    best_weights_pth = out_dir / "best_weights.pth"
    log_rows: List[Dict[str, Any]] = []
    best_val_dice = -1.0
    best_epoch = 0
    patience_counter = 0
    t_start = time.perf_counter()

    for epoch in range(1, args.max_epochs + 1):
        t_ep = time.perf_counter()
        curr_lr = optimizer.param_groups[0]["lr"]
        t_loss, t_bce, t_dice = train_one_epoch(
            model, train_loader, criterion, optimizer, scaler, device, use_amp
        )
        v_loss, v_dice, v_iou = validate(model, val_loader, criterion, device, use_amp)
        scheduler.step(v_dice)
        ep_sec = time.perf_counter() - t_ep

        log_rows.append(
            {
                "epoch": epoch,
                "train_loss": t_loss,
                "train_bce": t_bce,
                "train_dice": t_dice,
                "val_loss": v_loss,
                "val_dice": v_dice,
                "val_iou": v_iou,
                "lr": curr_lr,
                "epoch_sec": ep_sec,
            }
        )

        marker = ""
        if v_dice > best_val_dice:
            best_val_dice = v_dice
            best_epoch = epoch
            patience_counter = 0
            marker = " [BEST]"
            if args.save_optimizer:
                torch.save(
                    {
                        "epoch": epoch,
                        "model_state_dict": model.state_dict(),
                        "optimizer_state_dict": optimizer.state_dict(),
                        "val_dice": v_dice,
                        "val_iou": v_iou,
                    },
                    best_pth,
                )
            torch.save(model.state_dict(), best_weights_pth)
        else:
            patience_counter += 1

        print(
            f"Epoch [{epoch:02d}/{args.max_epochs:02d}] Loss {t_loss:.4f} | "
            f"ValDice {v_dice:.4f} | LR {curr_lr:.2e} | {ep_sec:.1f}s{marker}"
        )
        if patience_counter >= args.patience:
            print(f"Early stopping at epoch {epoch} (patience={args.patience}).")
            break

    duration_sec = time.perf_counter() - t_start
    peak_vram_mb = (
        torch.cuda.max_memory_allocated(device) / (1024**2) if use_amp else 0.0
    )

    with open(out_dir / "log.csv", "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(log_rows[0].keys()))
        writer.writeheader()
        writer.writerows(log_rows)

    best_state = torch.load(best_weights_pth, map_location=device, weights_only=True)
    model.load_state_dict(best_state)
    test_summary, _ = evaluate_model(
        model,
        test_loader,
        device,
        results_csv_path=out_dir / "per_image.csv",
        threshold=THRESHOLD,
    )

    result = {
        "arch": args.arch,
        "norm": args.norm,
        "seed": args.seed,
        "split": args.split,
        "parameters": param_count,
        "batch_size": batch_size,
        "best_epoch": best_epoch,
        "epochs_ran": len(log_rows),
        "best_val_dice": best_val_dice,
        "test_metrics": test_summary,
        "data_meta": {
            "train_samples": data_meta["train_samples"],
            "val_samples": data_meta["val_samples"],
            "test_samples": data_meta["test_samples"],
        },
        "duration_sec": duration_sec,
        "pytorch_version": torch.__version__,
        "cuda_version": torch.version.cuda or "none",
        "driver_version": get_driver_version(),
        "gpu_name": torch.cuda.get_device_name(0) if use_amp else "CPU",
        "peak_vram_mb": peak_vram_mb,
        "threshold": THRESHOLD,
    }
    (out_dir / "result.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description="Train WoundAI segmentation model.")
    parser.add_argument(
        "--arch",
        required=True,
        choices=[
            "unet_scratch",
            "resnet34_random",
            "resnet34_pretrained",
            "resnext50_random",
            "resnext50_pretrained",
        ],
    )
    parser.add_argument("--norm", required=True, choices=["zero_one", "imagenet"])
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--split", default="v2", choices=["v2", "v1"])
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--dataset-dir", type=Path, default=DEFAULT_DATASET_DIR)
    parser.add_argument("--split-file", type=Path, default=DEFAULT_SPLIT_V2)
    parser.add_argument("--v1-metadata", type=Path, default=DEFAULT_V1_METADATA)
    parser.add_argument("--batch-size", type=int, default=8)
    parser.add_argument("--max-epochs", "--epochs", dest="max_epochs", type=int, default=40)
    parser.add_argument("--patience", type=int, default=15)
    parser.add_argument("--limit-samples", type=int, default=0)
    parser.add_argument("--save-optimizer", action="store_true", default=False)
    args = parser.parse_args()

    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")

    candidates = [b for b in [args.batch_size, 4, 2, 1] if b <= args.batch_size]
    batch_sizes = list(dict.fromkeys(candidates))
    for bs in batch_sizes:
        try:
            print(
                f"Run {args.arch} | norm={args.norm} | seed={args.seed} | split={args.split} | bs={bs}"
            )
            result = _train_once(args, bs, device, out_dir)
            print(
                f"Done: BestValDice={result['best_val_dice']:.4f} | "
                f"TestMeanDice={result['test_metrics']['mean_dice']:.4f} | "
                f"{result['duration_sec']:.1f}s"
            )
            return
        except torch.cuda.OutOfMemoryError:
            print(f"OOM at batch_size={bs}; retrying smaller batch size.")
            torch.cuda.empty_cache()

    raise RuntimeError("Training failed due to CUDA OutOfMemory even at batch_size=1.")


if __name__ == "__main__":
    main()
