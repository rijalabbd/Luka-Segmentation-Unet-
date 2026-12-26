"""Copy LUTSeg dataset into repo raw/ and build clean train/val/test folders from split_v2.json.

Does NOT delete or modify the original source folder.
"""

from __future__ import annotations

import json
from pathlib import Path
import shutil

SRC_DATASET = Path(r"C:\kuliah\projek akhir\luka proto\dataset")
REPO_ROOT = Path(__file__).resolve().parents[2]
RAW_DST = REPO_ROOT / "ml" / "data" / "raw" / "lutseg"
SPLIT_JSON = REPO_ROOT / "ml" / "data" / "splits" / "split_v2.json"
PROC_DST = REPO_ROOT / "ml" / "data" / "processed" / "split_v2"

SKIP_TOP_LEVEL = {".cache"}
IMG_EXTS = {".jpg", ".jpeg", ".png"}


def copy_raw_dataset() -> None:
    if not SRC_DATASET.is_dir():
        raise FileNotFoundError(f"Sumber dataset tidak ditemukan: {SRC_DATASET}")
    RAW_DST.mkdir(parents=True, exist_ok=True)
    copied_items = []
    for item in sorted(SRC_DATASET.iterdir()):
        if item.name in SKIP_TOP_LEVEL:
            continue
        dst = RAW_DST / item.name
        if item.is_dir():
            shutil.copytree(item, dst, dirs_exist_ok=True)
        else:
            shutil.copy2(item, dst)
        copied_items.append(item.name)
    print(f"Copied raw dataset items ({len(copied_items)}) -> {RAW_DST}")
    print("  Items:", ", ".join(copied_items))


def build_split_folders() -> None:
    manifest = json.loads(SPLIT_JSON.read_text(encoding="utf-8"))

    img_root = RAW_DST / "Images"
    mask_root = RAW_DST / "Wound_Masks"
    img_by_stem = {
        p.stem: p
        for p in img_root.rglob("*")
        if p.is_file() and p.suffix.lower() in IMG_EXTS
    }
    mask_by_stem = {
        p.stem: p
        for p in mask_root.rglob("*")
        if p.is_file() and p.suffix.lower() in IMG_EXTS
    }

    if PROC_DST.exists():
        shutil.rmtree(PROC_DST)
    PROC_DST.mkdir(parents=True, exist_ok=True)

    summary_rows = []
    seen_patients: dict[str, str] = {}
    total_imgs = 0
    total_masks = 0

    for split_name in ("train", "val", "test"):
        patients: list[str] = manifest[split_name]["patients"]
        images: list[str] = manifest[split_name]["images"]

        for pid in patients:
            if pid in seen_patients:
                raise RuntimeError(f"Patient overlap terdeteksi: {pid} ada di {seen_patients[pid]} & {split_name}")
            seen_patients[pid] = split_name

        split_img_dir = PROC_DST / split_name / "images"
        split_msk_dir = PROC_DST / split_name / "masks"
        split_img_dir.mkdir(parents=True, exist_ok=True)
        split_msk_dir.mkdir(parents=True, exist_ok=True)

        img_count = 0
        msk_count = 0
        for image_id in images:
            if image_id not in img_by_stem:
                raise FileNotFoundError(f"Citra tidak ditemukan: {image_id}")
            if image_id not in mask_by_stem:
                raise FileNotFoundError(f"Masker tidak ditemukan: {image_id}")

            src_img = img_by_stem[image_id]
            src_msk = mask_by_stem[image_id]
            # Preserve Patient_X subfolder structure
            patient_folder = src_img.parent.name
            if patient_folder not in patients:
                raise RuntimeError(f"Citra {image_id} berada di folder {patient_folder}, bukan daftar {split_name}")

            dst_img = split_img_dir / patient_folder / src_img.name
            dst_msk = split_msk_dir / patient_folder / src_msk.name
            dst_img.parent.mkdir(parents=True, exist_ok=True)
            dst_msk.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src_img, dst_img)
            shutil.copy2(src_msk, dst_msk)
            img_count += 1
            msk_count += 1

        total_imgs += img_count
        total_masks += msk_count
        summary_rows.append((split_name, len(patients), img_count, msk_count, patients))
        print(f"Split {split_name:5s}: {len(patients):2d} pasien | {img_count:2d} citra | {msk_count:2d} masker")

    assert total_imgs == 141 and total_masks == 141, f"Total tidak 141/141: {total_imgs}/{total_masks}"
    shutil.copy2(SPLIT_JSON, PROC_DST / "split_v2.json")

    # Write clean Indonesian README
    readme_lines = [
        "# Dataset LUTSeg Terpisah (`split_v2`)",
        "",
        "Folder ini merupakan salinan dataset LUTSeg yang sudah dipisahkan per pasien sesuai `split_v2.json` agar bebas kebocoran data (*data leakage*).",
        "",
        "## Struktur Folder",
        "",
        "```text",
        "ml/data/",
        "├── raw/lutseg/              # Dataset utuh asli (Images, Wound_Masks, Masks, gold_standard, metadata)",
        "├── splits/split_v2.json     # Daftar resmi pembagian pasien",
        "└── processed/split_v2/      # Salinan siap pakai terpisah train / val / test",
        "    ├── train/",
        "    │   ├── images/Patient_X/",
        "    │   └── masks/Patient_X/",
        "    ├── val/",
        "    │   ├── images/Patient_X/",
        "    │   └── masks/Patient_X/",
        "    ├── test/",
        "    │   ├── images/Patient_X/",
        "    │   └── masks/Patient_X/",
        "    └── split_v2.json",
        "```",
        "",
        "## Ringkasan Pembagian",
        "",
        "| Subset | Jumlah Pasien | Citra | Masker | Daftar Pasien |",
        "|:--|--:|--:|--:|:--|",
    ]
    for split_name, npat, ni, nm, pats in summary_rows:
        readme_lines.append(
            f"| `{split_name}` | {npat} | {ni} | {nm} | {', '.join(pats)} |"
        )
    readme_lines += [
        f"| **Total** | **39** | **{total_imgs}** | **{total_masks}** | **0 irisan pasien antarsubset** |",
        "",
        "> **Catatan:** Folder sumber lama `C:\\kuliah\\projek akhir\\luka proto\\dataset` tidak dihapus dan tetap utuh.",
        "> Folder `ml/data/raw/` dan `ml/data/processed/` sudah otomatis diabaikan oleh `.gitignore`.",
        "",
    ]
    (PROC_DST / "README.md").write_text("\n".join(readme_lines), encoding="utf-8")
    print(f"VERIFIED: {total_imgs} citra, {total_masks} masker, 0 patient overlap.")
    print(f"README written -> {PROC_DST / 'README.md'}")


if __name__ == "__main__":
    copy_raw_dataset()
    build_split_folders()
