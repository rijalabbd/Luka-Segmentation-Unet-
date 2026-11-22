import argparse
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))

from data import DEFAULT_SPLIT_V2, LUTSegWoundDataset, WoundPreprocessor, load_split_samples
from models import build_model, count_parameters

DEFAULT_DATASET_DIR = Path(r"C:\kuliah\projek akhir\luka proto\dataset")
DEFAULT_V1_METADATA = Path(r"C:\kuliah\projek akhir\luka proto\outputs\patient_metadata.csv")


def main() -> None:
    parser = argparse.ArgumentParser(description="Unit checks for WoundAI ML pipeline.")
    parser.add_argument("--dataset-dir", type=Path, default=DEFAULT_DATASET_DIR)
    args = parser.parse_args()

    resnet_params = count_parameters(build_model("resnet34_random"))
    assert resnet_params == 24_860_105, f"Expected 24860105, got {resnet_params}"
    print(f"PASS resnet34_random params == {resnet_params:,}")

    unet_params = count_parameters(build_model("unet_scratch"))
    assert unet_params == 7_763_041, f"Expected 7763041, got {unet_params}"
    print(f"PASS unet_scratch params == {unet_params:,}")

    for split_name in ("v2", "v1"):
        train_s, val_s, test_s, patients = load_split_samples(
            dataset_dir=args.dataset_dir,
            split=split_name,
            split_file=DEFAULT_SPLIT_V2,
            v1_metadata_csv=DEFAULT_V1_METADATA,
        )
        assert len(train_s) + len(val_s) + len(test_s) == 141
        total_patients = sum(len(v) for v in patients.values())
        assert total_patients == 39
        print(
            f"PASS split={split_name} disjoint: patients={[len(patients[k]) for k in ('train','val','test')]}, "
            f"images={[len(train_s), len(val_s), len(test_s)]}"
        )

    ds = LUTSegWoundDataset(
        train_s + val_s + test_s, WoundPreprocessor(image_size=256, normalization="zero_one")
    )
    for idx in range(len(ds)):
        img_t, mask_t, _ = ds[idx]
        assert img_t.shape == (3, 256, 256)
        assert mask_t.shape == (1, 256, 256)
        unique_vals = set(mask_t.unique().tolist())
        assert unique_vals.issubset({0.0, 1.0}), f"Invalid mask values: {unique_vals}"
    print(f"PASS mask binary {{0, 1}} check across all {len(ds)} samples")


if __name__ == "__main__":
    main()
