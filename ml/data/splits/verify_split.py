"""Verifikasi manifest split_v2.json tanpa memuat PyTorch atau model."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import random
import re

DEFAULT_SPLIT_JSON = Path(__file__).resolve().parent / "split_v2.json"
DEFAULT_DATASET_DIR = Path(r"C:\kuliah\projek akhir\luka proto\dataset")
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


def main() -> int:
    parser = argparse.ArgumentParser(description="Verify split_v2.json invariants.")
    parser.add_argument("--split-json", type=Path, default=DEFAULT_SPLIT_JSON)
    parser.add_argument("--dataset-dir", type=Path, default=DEFAULT_DATASET_DIR)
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
        match = re.match(r"^P(\d+)", img_id)
        if not match or not (masks_root / f"Patient_{match.group(1)}" / f"{img_id}.png").is_file():
            missing_masks.append(img_id)

    v1 = reconstruct_split_v1(list(set(all_pats_flat)), seed=int(data.get("seed", 42)))
    moved_from_val = {m["patient_id"] for m in data.get("moved", []) if m.get("from") == "val"}
    val_literal_same = pat_sets["val"] == v1["val"]
    val_preserved = pat_sets["val"] == (v1["val"] - moved_from_val)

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
            val_preserved,
            f"literal_same_as_v1={val_literal_same} (dipindah_dari_val={sorted(moved_from_val)}, val_v2={len(pat_sets['val'])})",
        ),
    ]

    for name, ok, detail in checks:
        print(f"[{'PASS' if ok else 'FAIL'}] {name}: {detail}")

    return 0 if all(ok for _, ok, _ in checks) else 1


if __name__ == "__main__":
    raise SystemExit(main())
