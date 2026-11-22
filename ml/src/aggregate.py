import argparse
import csv
import json
from collections import defaultdict
from pathlib import Path
from typing import Any, Dict, List, Tuple

import numpy as np

CONFIG_ORDER = [
    ("unet_scratch", "zero_one"),
    ("unet_scratch", "imagenet"),
    ("resnet34_pretrained", "zero_one"),
    ("resnet34_pretrained", "imagenet"),
    ("resnet34_random", "zero_one"),
]


def _fmt_mean_std(values: List[float]) -> str:
    arr = np.asarray(values, dtype=np.float64)
    std = float(np.std(arr, ddof=1)) if len(arr) > 1 else 0.0
    return f"{np.mean(arr):.4f} ± {std:.4f}"


def aggregate(experiments_dir: Path) -> Tuple[str, List[Dict[str, Any]]]:
    experiments_dir = Path(experiments_dir)
    grouped: Dict[Tuple[str, str], List[Dict[str, Any]]] = defaultdict(list)
    per_image_rows: List[Dict[str, Any]] = []

    for res_file in sorted(experiments_dir.glob("*/result.json")):
        run_dir = res_file.parent
        if run_dir.name.startswith(("_", "parity_")):
            continue
        data = json.loads(res_file.read_text(encoding="utf-8"))
        key = (data["arch"], data["norm"])
        grouped[key].append(data)

        csv_path = run_dir / "per_image.csv"
        if csv_path.exists():
            with open(csv_path, "r", encoding="utf-8") as f:
                for row in csv.DictReader(f):
                    per_image_rows.append(
                        {
                            "arch": data["arch"],
                            "norm": data["norm"],
                            "seed": data["seed"],
                            **row,
                        }
                    )

    lines = [
        "| Arch | Norm | Seeds | Dice | IoU | Precision | Recall | Median Dice | RAE Median |",
        "|:-----|:-----|------:|-----:|----:|----------:|-------:|------------:|-----------:|",
    ]
    ordered_keys = [k for k in CONFIG_ORDER if k in grouped] + [
        k for k in sorted(grouped) if k not in CONFIG_ORDER
    ]
    for arch, norm in ordered_keys:
        runs = grouped[(arch, norm)]
        tm = [r["test_metrics"] for r in runs]
        lines.append(
            f"| `{arch}` | `{norm}` | {len(runs)} | "
            f"{_fmt_mean_std([m['mean_dice'] for m in tm])} | "
            f"{_fmt_mean_std([m['mean_iou'] for m in tm])} | "
            f"{_fmt_mean_std([m['mean_precision'] for m in tm])} | "
            f"{_fmt_mean_std([m['mean_recall'] for m in tm])} | "
            f"{_fmt_mean_std([m['median_dice'] for m in tm])} | "
            f"{_fmt_mean_std([m['median_relative_area_error'] for m in tm])} |"
        )

    return "\n".join(lines) + "\n", per_image_rows


def main() -> None:
    parser = argparse.ArgumentParser(description="Aggregate SK-1 experiment results.")
    parser.add_argument("--experiments-dir", type=Path, default=Path("ml/experiments"))
    args = parser.parse_args()

    md_table, per_image_rows = aggregate(args.experiments_dir)
    md_path = args.experiments_dir / "sk1_summary.md"
    csv_path = args.experiments_dir / "sk1_per_image.csv"
    md_path.write_text(md_table, encoding="utf-8")

    if per_image_rows:
        with open(csv_path, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=list(per_image_rows[0].keys()))
            writer.writeheader()
            writer.writerows(per_image_rows)

    print(md_table)
    print(f"Saved: {md_path} ({len(per_image_rows)} per-image rows -> {csv_path})")


if __name__ == "__main__":
    main()
