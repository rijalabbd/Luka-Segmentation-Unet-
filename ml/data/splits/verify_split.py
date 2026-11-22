"""Verifikasi manifest split_v2.json tanpa memuat PyTorch atau model."""

from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path
import random
import re

DEFAULT_SPLIT_JSON = Path(__file__).resolve().parent / "split_v2.json"
DEFAULT_DATASET_DIR = Path(r"C:\kuliah\projek akhir\luka proto\dataset")
DEFAULT_INVENTORY_CSV = (
    Path(__file__).resolve().parents[2] / "reports" / "dataset_inventory_per_image.csv"
)
EXPECTED_TEST_PATIENTS = {
    "Patient_10",
    "Patient_15",
    "Patient_16",
    "Patient_17",
    "Patient_18",
    "Patient_22",
    "Patient_23",
    "Patient_25",
}


def reconstruct_split_v1(all_patients: list[str], seed: int = 42) -> dict[str, set[str]]:
    patients = sorted(all_patients)
    random.Random(seed).shuffle(patients)
    n_train = round(len(patients) * 0.70)
    n_val = round(len(patients) * 0.15)
    return {
        "train": set(patients[:n_train]),
        "val": set(patients[n_train : n_train + n_val]),
        "test": set(patients[n_train + n_val :]),
    }


def mask_path_for(masks_root: Path, img_id: str) -> Path | None:
    match = re.match(r"^P(\d+)", img_id)
    if not match:
        return None
    return masks_root / f"Patient_{match.group(1)}" / f"{img_id}.png"


def load_val_small_images(
    val_images: list[str], masks_root: Path, inventory_csv: Path
) -> list[tuple[str, float]]:
    if inventory_csv.is_file():
        with inventory_csv.open("r", encoding="utf-8-sig", newline="") as f:
            areas = {r["image_id"]: float(r["area_pct_256"]) for r in csv.DictReader(f)}
        return [(img, areas[img]) for img in val_images if img in areas and areas[img] < 2.0]

    # Fallback langsung ke mask jika CSV inventaris (di-gitignore) tidak tersedia
    import numpy as np
    from PIL import Image, ImageOps

    small: list[tuple[str, float]] = []
    for img_id in val_images:
        mpath = mask_path_for(masks_root, img_id)
        if mpath is None or not mpath.is_file():
            continue
        with Image.open(mpath) as m_img:
            m_256 = ImageOps.exif_transpose(m_img).convert("L").resize(
                (256, 256), resample=Image.Resampling.NEAREST
            )
            pct = float((np.asarray(m_256, dtype=np.uint8) > 127).sum()) / 65536.0 * 100.0
        if pct < 2.0:
            small.append((img_id, pct))
    return small


def main() -> int:
    parser = argparse.ArgumentParser(description="Verify split_v2.json invariants.")
    parser.add_argument("--split-json", type=Path, default=DEFAULT_SPLIT_JSON)
    parser.add_argument("--dataset-dir", type=Path, default=DEFAULT_DATASET_DIR)
    parser.add_argument("--inventory-csv", type=Path, default=DEFAULT_INVENTORY_CSV)
    args = parser.parse_args()

    data = json.loads(args.split_json.read_text(encoding="utf-8"))
    subsets = ("train", "val", "test")
    pat_lists = {s: list(data[s]["patients"]) for s in subsets}
    img_lists = {s: list(data[s]["images"]) for s in subsets}
    pat_sets = {s: set(pat_lists[s]) for s in subsets}

    overlaps = (
        (pat_sets["train"] & pat_sets["val"])
        | (pat_sets["train"] & pat_sets["test"])
        | (pat_sets["val"] & pat_sets["test"])
    )
    all_pats_flat = [p for s in subsets for p in pat_lists[s]]
    all_imgs_flat = [i for s in subsets for i in img_lists[s]]

    masks_root = args.dataset_dir / "Wound_Masks"
    missing_masks: list[str] = []
    for img_id in all_imgs_flat:
        mpath = mask_path_for(masks_root, img_id)
        if mpath is None or not mpath.is_file():
            missing_masks.append(img_id)

    v1 = reconstruct_split_v1(list(set(all_pats_flat)), seed=int(data.get("seed", 42)))
    expected_val_v2 = (v1["val"] - {"Patient_15"}) | {"Patient_7"}
    val_small = load_val_small_images(img_lists["val"], masks_root, args.inventory_csv)

    checks = [
        ("disjoint_patients", len(overlaps) == 0, f"overlap={sorted(overlaps)}"),
        (
            "complete_39_patients_141_images",
            len(all_pats_flat) == 39
            and len(set(all_pats_flat)) == 39
            and len(all_imgs_flat) == 141
            and len(set(all_imgs_flat)) == 141,
            f"patients={len(all_pats_flat)}, unique_patients={len(set(all_pats_flat))}, "
            f"images={len(all_imgs_flat)}, unique_images={len(set(all_imgs_flat))}",
        ),
        ("all_masks_exist", len(missing_masks) == 0, f"missing={len(missing_masks)}"),
        ("exact_8_test_patients", pat_sets["test"] == EXPECTED_TEST_PATIENTS, f"count={len(pat_sets['test'])}"),
        (
            "val_unchanged_except_moved",
            pat_sets["val"] == expected_val_v2,
            f"val_v2={sorted(pat_sets['val'], key=lambda p: int(p.split('_')[1]))}",
        ),
        (
            "val_has_small_wound_lt_2pct",
            len(val_small) >= 1,
            f"count={len(val_small)}, examples={[f'{k}({v:.2f}%)' for k, v in val_small]}",
        ),
    ]

    for name, ok, detail in checks:
        print(f"[{'PASS' if ok else 'FAIL'}] {name}: {detail}")

    return 0 if all(ok for _, ok, _ in checks) else 1


if __name__ == "__main__":
    raise SystemExit(main())
