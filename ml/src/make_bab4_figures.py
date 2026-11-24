import json
from pathlib import Path
import shutil

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

REPO_ROOT = Path(__file__).resolve().parents[2]
EXP_DIR = REPO_ROOT / "ml" / "experiments"
OUT_DIR = REPO_ROOT / "bab4" / "figures"

CONFIGS = [
    ("unet_scratch", "zero_one", "(1) U-Net\n[0, 1]"),
    ("unet_scratch", "imagenet", "(2) U-Net\nImageNet"),
    ("resnet34_pretrained", "zero_one", "(3) ResNet-34\nPretrained [0, 1]"),
    ("resnet34_pretrained", "imagenet", "(4) ResNet-34\nPretrained ImageNet"),
    ("resnet34_random", "zero_one", "(5) ResNet-34\nAcak [0, 1]"),
]
SEEDS = [42, 123, 2024]
SEED_STYLES = {
    42: ("o", "#1b9e77", -0.11),
    123: ("s", "#d95f02", 0.0),
    2024: ("^", "#7570b3", 0.11),
}
OVERLAY_IDS = ["P10T_2", "P17T_1", "P22T_1", "P23T_1"]


def make_dice_sk1_figure(out_path: Path) -> None:
    means, sds, per_seed = [], [], {s: [] for s in SEEDS}
    for arch, norm, _ in CONFIGS:
        vals = []
        for s in SEEDS:
            res_path = EXP_DIR / f"{arch}_{norm}_seed{s}" / "result.json"
            data = json.loads(res_path.read_text(encoding="utf-8"))
            d = float(data["test_metrics"]["mean_dice"])
            vals.append(d)
            per_seed[s].append(d)
        means.append(float(np.mean(vals)))
        sds.append(float(np.std(vals, ddof=1)))

    x = np.arange(len(CONFIGS))
    fig, ax = plt.subplots(figsize=(9.2, 4.8), dpi=200)

    ax.errorbar(
        x,
        means,
        yerr=sds,
        fmt="D",
        color="#111111",
        markersize=6.5,
        elinewidth=1.6,
        capsize=5,
        capthick=1.4,
        zorder=4,
        label="Rata-rata ± SD (ddof=1)",
    )
    for s in SEEDS:
        marker, color, dx = SEED_STYLES[s]
        ax.scatter(
            x + dx,
            per_seed[s],
            marker=marker,
            s=55,
            color=color,
            edgecolors="white",
            linewidths=0.7,
            zorder=5,
            label=f"Seed {s}",
        )

    for xi, m, sd in zip(x, means, sds):
        lbl = f"{m:.3f}".replace(".", ",")
        top = max(m + sd, max(per_seed[s][xi] for s in SEEDS))
        ax.text(xi, top + 0.015, lbl, ha="center", va="bottom", fontsize=9, fontweight="bold", color="#222222")

    ax.set_xticks(x)
    ax.set_xticklabels([c[2] for c in CONFIGS], fontsize=9)
    ax.set_ylabel("Dice Uji Rata-rata (N = 27 citra)", fontsize=10)
    ax.set_ylim(0.38, 0.80)
    ax.yaxis.set_major_formatter(plt.FuncFormatter(lambda v, _: f"{v:.2f}".replace(".", ",")))
    ax.grid(axis="y", linestyle="--", alpha=0.35)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.legend(frameon=True, loc="lower right", ncol=2, fontsize=8.5)
    plt.tight_layout()
    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_path, bbox_inches="tight")
    plt.close(fig)


def copy_overlays(out_dir: Path) -> None:
    src_dir = EXP_DIR / "sk2" / "figures"
    out_dir.mkdir(parents=True, exist_ok=True)
    for iid in OVERLAY_IDS:
        src = src_dir / f"overlay_{iid}.png"
        assert src.is_file(), f"Missing overlay: {src}"
        shutil.copy2(src, out_dir / src.name)


def main() -> None:
    make_dice_sk1_figure(OUT_DIR / "gambar_4_1_dice_sk1.png")
    copy_overlays(OUT_DIR)
    created = sorted(p.name for p in OUT_DIR.glob("*.png"))
    assert len(created) == 5, f"Expected 5 PNGs, got {created}"
    print(f"Generated {len(created)} figures in {OUT_DIR}: {created}")


if __name__ == "__main__":
    main()
