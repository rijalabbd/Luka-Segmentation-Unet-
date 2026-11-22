import argparse
import subprocess
import sys
from pathlib import Path

SK1_MATRIX = [
    ("unet_scratch", "zero_one"),
    ("unet_scratch", "imagenet"),
    ("resnet34_pretrained", "zero_one"),
    ("resnet34_pretrained", "imagenet"),
    ("resnet34_random", "zero_one"),
]
SEEDS = [42, 123, 2024]


def main() -> None:
    parser = argparse.ArgumentParser(description="Run full SK-1 ablation matrix.")
    parser.add_argument(
        "--dataset-dir",
        type=Path,
        default=Path(r"C:\kuliah\projek akhir\luka proto\dataset"),
    )
    parser.add_argument("--out-dir", type=Path, default=Path("ml/experiments"))
    parser.add_argument("--split", default="v2", choices=["v2", "v1"])
    parser.add_argument(
        "--split-file",
        type=Path,
        default=Path("ml/data/splits/split_v2.json"),
    )
    parser.add_argument("--epochs", type=int, default=40)
    parser.add_argument("--limit-samples", type=int, default=0)
    parser.add_argument("--seeds", nargs="+", type=int, default=SEEDS)
    parser.add_argument("--save-optimizer", action="store_true", default=False)
    args = parser.parse_args()

    train_script = Path(__file__).resolve().parent / "train.py"
    total = len(SK1_MATRIX) * len(args.seeds)
    done = skipped = 0

    for idx, ((arch, norm), seed) in enumerate(
        ((cfg, s) for cfg in SK1_MATRIX for s in args.seeds), start=1
    ):
        run_dir = args.out_dir / f"{arch}_{norm}_seed{seed}"
        if (run_dir / "result.json").exists():
            print(f"[{idx}/{total}] SKIP {run_dir.name} (result.json exists)")
            skipped += 1
            continue

        print(f"[{idx}/{total}] START {run_dir.name}")
        cmd = [
            sys.executable,
            str(train_script),
            "--arch",
            arch,
            "--norm",
            norm,
            "--seed",
            str(seed),
            "--split",
            args.split,
            "--split-file",
            str(args.split_file),
            "--dataset-dir",
            str(args.dataset_dir),
            "--epochs",
            str(args.epochs),
            "--limit-samples",
            str(args.limit_samples),
            "--out",
            str(run_dir),
        ]
        if args.save_optimizer:
            cmd.append("--save-optimizer")
        subprocess.run(cmd, check=True)
        done += 1

    print(f"SK-1 complete: executed={done}, skipped={skipped}, total={total}")


if __name__ == "__main__":
    main()
