import csv
import json
import random
import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
from PIL import Image
import torch
from torch.utils.data import DataLoader, Dataset
import torchvision.transforms.functional as TF

DEFAULT_SPLIT_V2 = Path(__file__).resolve().parents[1] / "data" / "splits" / "split_v2.json"
IMAGENET_MEAN = np.array([0.485, 0.456, 0.406], dtype=np.float32).reshape(1, 1, 3)
IMAGENET_STD = np.array([0.229, 0.224, 0.225], dtype=np.float32).reshape(1, 1, 3)


def extract_time_point(stem: str) -> str:
    match = re.search(r"T_?(\d+)", stem, re.IGNORECASE)
    return f"T{match.group(1)}" if match else stem


class WoundPreprocessor:
    """Resize 256x256 (bilinear RGB, nearest mask > 127) and normalize RGB."""

    def __init__(self, image_size: int = 256, normalization: str = "zero_one"):
        if normalization not in {"zero_one", "imagenet"}:
            raise ValueError(f"Unsupported normalization: {normalization}")
        self.image_size = (image_size, image_size)
        self.normalization = normalization

    def preprocess_image(self, img: Image.Image) -> torch.Tensor:
        if img.mode != "RGB":
            img = img.convert("RGB")
        img_resized = img.resize(self.image_size, resample=Image.Resampling.BILINEAR)
        img_np = np.array(img_resized, dtype=np.float32) / 255.0
        if self.normalization == "imagenet":
            img_np = (img_np - IMAGENET_MEAN) / IMAGENET_STD
        return torch.from_numpy(img_np).permute(2, 0, 1).contiguous()

    def preprocess_mask(self, mask: Image.Image) -> torch.Tensor:
        if mask.mode != "L":
            mask = mask.convert("L")
        mask_resized = mask.resize(self.image_size, resample=Image.Resampling.NEAREST)
        mask_np = np.array(mask_resized, dtype=np.float32)
        binary = (mask_np > 127.0).astype(np.float32)
        return torch.from_numpy(binary).unsqueeze(0).contiguous()


class SynchronizedWoundAugmentor:
    """Apply identical HFlip(0.5) and Rotate(+-15 deg) to image and mask."""

    def __init__(self, hflip_prob: float = 0.5, max_rotation_deg: float = 15.0):
        self.hflip_prob = hflip_prob
        self.max_rotation_deg = max_rotation_deg

    def __call__(
        self, img: Image.Image, mask: Image.Image
    ) -> Tuple[Image.Image, Image.Image]:
        if random.random() < self.hflip_prob:
            img = TF.hflip(img)
            mask = TF.hflip(mask)
        if self.max_rotation_deg > 0:
            angle = random.uniform(-self.max_rotation_deg, self.max_rotation_deg)
            img = TF.rotate(img, angle, interpolation=TF.InterpolationMode.BILINEAR)
            mask = TF.rotate(mask, angle, interpolation=TF.InterpolationMode.NEAREST)
        return img, mask


class LUTSegWoundDataset(Dataset):
    def __init__(
        self,
        samples: List[Dict[str, Any]],
        preprocessor: WoundPreprocessor,
        augmentor: Optional[SynchronizedWoundAugmentor] = None,
    ):
        self.samples = samples
        self.preprocessor = preprocessor
        self.augmentor = augmentor

    def __len__(self) -> int:
        return len(self.samples)

    def __getitem__(
        self, idx: int
    ) -> Tuple[torch.Tensor, torch.Tensor, Dict[str, Any]]:
        item = self.samples[idx]
        img = Image.open(item["image_path"]).convert("RGB")
        mask = Image.open(item["mask_path"]).convert("L")
        if self.augmentor is not None:
            img, mask = self.augmentor(img, mask)
        return (
            self.preprocessor.preprocess_image(img),
            self.preprocessor.preprocess_mask(mask),
            {
                "patient_id": item["patient_id"],
                "image_id": item["image_id"],
                "time_point": item["time_point"],
                "image_path": str(item["image_path"]),
                "mask_path": str(item["mask_path"]),
            },
        )


def discover_lutseg_samples(dataset_dir: Path) -> List[Dict[str, Any]]:
    dataset_dir = Path(dataset_dir)
    images_dir = dataset_dir / "Images"
    masks_dir = dataset_dir / "Wound_Masks"
    samples: List[Dict[str, Any]] = []
    for wf in sorted(masks_dir.rglob("*.png")):
        patient_id = wf.parent.name
        stem = wf.stem
        img_candidates = sorted((images_dir / patient_id).glob(f"{stem}.*"))
        if img_candidates:
            samples.append(
                {
                    "patient_id": patient_id,
                    "image_id": stem,
                    "time_point": extract_time_point(stem),
                    "image_path": img_candidates[0],
                    "mask_path": wf,
                }
            )
    return samples


def _assert_disjoint_patients(
    train_s: List[Dict[str, Any]],
    val_s: List[Dict[str, Any]],
    test_s: List[Dict[str, Any]],
) -> Dict[str, List[str]]:
    tp = {s["patient_id"] for s in train_s}
    vp = {s["patient_id"] for s in val_s}
    ep = {s["patient_id"] for s in test_s}
    assert not (tp & vp), f"Train/Val patient overlap: {tp & vp}"
    assert not (tp & ep), f"Train/Test patient overlap: {tp & ep}"
    assert not (vp & ep), f"Val/Test patient overlap: {vp & ep}"
    return {"train": sorted(tp), "val": sorted(vp), "test": sorted(ep)}


def _load_split_v2(
    dataset_dir: Path, split_file: Path
) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]], List[Dict[str, Any]]]:
    manifest = json.loads(Path(split_file).read_text(encoding="utf-8"))
    by_id = {s["image_id"]: s for s in discover_lutseg_samples(dataset_dir)}
    subsets: Dict[str, List[Dict[str, Any]]] = {}
    for name in ("train", "val", "test"):
        allowed_patients = set(manifest[name]["patients"])
        items = []
        for image_id in manifest[name]["images"]:
            if image_id not in by_id:
                raise FileNotFoundError(f"Image '{image_id}' missing in {dataset_dir}")
            sample = dict(by_id[image_id])
            if sample["patient_id"] not in allowed_patients:
                raise ValueError(
                    f"Manifest mismatch for {image_id}: patient {sample['patient_id']} not in {name}"
                )
            sample["split"] = name
            items.append(sample)
        subsets[name] = items
    return subsets["train"], subsets["val"], subsets["test"]


def _load_split_v1(
    dataset_dir: Path, v1_metadata_csv: Optional[Path] = None
) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]], List[Dict[str, Any]]]:
    by_id = {s["image_id"]: s for s in discover_lutseg_samples(dataset_dir)}
    if v1_metadata_csv and Path(v1_metadata_csv).exists():
        subsets: Dict[str, List[Dict[str, Any]]] = {"train": [], "val": [], "test": []}
        with open(v1_metadata_csv, "r", encoding="utf-8") as f:
            for row in csv.DictReader(f):
                image_id = row["image_id"]
                sample = dict(by_id[image_id])
                sample["split"] = row["split"]
                subsets[row["split"]].append(sample)
        return subsets["train"], subsets["val"], subsets["test"]

    samples = list(by_id.values())
    patients = sorted({s["patient_id"] for s in samples})
    rng = random.Random(42)
    rng.shuffle(patients)
    n_train = round(len(patients) * 0.70)
    n_val = round(len(patients) * 0.15)
    train_p = set(patients[:n_train])
    val_p = set(patients[n_train : n_train + n_val])
    test_p = set(patients[n_train + n_val :])
    train_s = [dict(s, split="train") for s in samples if s["patient_id"] in train_p]
    val_s = [dict(s, split="val") for s in samples if s["patient_id"] in val_p]
    test_s = [dict(s, split="test") for s in samples if s["patient_id"] in test_p]
    return train_s, val_s, test_s


def load_split_samples(
    dataset_dir: Path,
    split: str = "v2",
    split_file: Optional[Path] = None,
    v1_metadata_csv: Optional[Path] = None,
) -> Tuple[
    List[Dict[str, Any]], List[Dict[str, Any]], List[Dict[str, Any]], Dict[str, List[str]]
]:
    if split == "v2":
        train_s, val_s, test_s = _load_split_v2(
            Path(dataset_dir), Path(split_file or DEFAULT_SPLIT_V2)
        )
    elif split == "v1":
        train_s, val_s, test_s = _load_split_v1(Path(dataset_dir), v1_metadata_csv)
    else:
        raise ValueError(f"Unsupported split: {split}")
    patient_sets = _assert_disjoint_patients(train_s, val_s, test_s)
    return train_s, val_s, test_s, patient_sets


def get_dataloaders(
    dataset_dir: Path,
    batch_size: int = 8,
    image_size: int = 256,
    normalization: str = "zero_one",
    split: str = "v2",
    split_file: Optional[Path] = None,
    v1_metadata_csv: Optional[Path] = None,
    use_augmentation: bool = True,
    limit_samples: int = 0,
    num_workers: int = 0,
) -> Tuple[DataLoader, DataLoader, DataLoader, Dict[str, Any]]:
    train_s, val_s, test_s, patient_sets = load_split_samples(
        dataset_dir=dataset_dir,
        split=split,
        split_file=split_file,
        v1_metadata_csv=v1_metadata_csv,
    )
    if limit_samples > 0:
        train_s = train_s[:limit_samples]
        val_s = val_s[:limit_samples]
        test_s = test_s[:limit_samples]

    preprocessor = WoundPreprocessor(image_size=image_size, normalization=normalization)
    augmentor = SynchronizedWoundAugmentor() if use_augmentation else None

    train_loader = DataLoader(
        LUTSegWoundDataset(train_s, preprocessor, augmentor),
        batch_size=batch_size,
        shuffle=True,
        num_workers=num_workers,
    )
    val_loader = DataLoader(
        LUTSegWoundDataset(val_s, preprocessor, None),
        batch_size=batch_size,
        shuffle=False,
        num_workers=num_workers,
    )
    test_loader = DataLoader(
        LUTSegWoundDataset(test_s, preprocessor, None),
        batch_size=batch_size,
        shuffle=False,
        num_workers=num_workers,
    )
    return train_loader, val_loader, test_loader, {
        "train_samples": len(train_s),
        "val_samples": len(val_s),
        "test_samples": len(test_s),
        "patients": patient_sets,
    }
