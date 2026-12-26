"""Model-free inventory script for the full LUTSeg dataset (141 images, 39 patients).

Strictly avoids importing PyTorch or loading any segmentation model/checkpoint so
patient/visit selection remains unbiased.

Outputs written to --output-dir (default: ml/reports):
  1. dataset_inventory_per_image.csv
  2. dataset_inventory_per_patient.csv
  3. dataset_inventory_per_patient.md
  4. dataset_ruler_review.html  (visual gallery for manual ruler tagging + CSV export)
"""

from __future__ import annotations

import argparse
import csv
from dataclasses import dataclass
import html
import json
from pathlib import Path
import re
import statistics
from urllib.parse import quote

import numpy as np
from PIL import Image, ImageOps

DEFAULT_DATASET_DIR = Path(r"C:\kuliah\projek akhir\luka proto\dataset")
DEFAULT_OUTPUT_DIR = Path(__file__).resolve().parent.parent / "reports"
CURRENT_TEST_PATIENTS = {
    "Patient_10",
    "Patient_16",
    "Patient_17",
    "Patient_22",
    "Patient_23",
    "Patient_25",
}
MASK_THRESHOLD = 127
TARGET_SIZE = (256, 256)
TOTAL_PIXELS_256 = 256 * 256


@dataclass
class ImageRecord:
    patient_id: str
    visit_order: int
    image_id: str
    image_rel_path: str
    mask_rel_path: str
    image_abs_path: Path
    width_px: int
    height_px: int
    wound_px_orig: int
    area_pct_orig: float
    wound_px_256: int
    area_pct_256: float
    has_ruler: str
    notes: str


def extract_patient_num(patient_id: str) -> int:
    m = re.search(r"(\d+)", patient_id)
    return int(m.group(1)) if m else 10**9


def extract_visit_order(image_id: str) -> int:
    m = re.search(r"T_?(\d+)", image_id, flags=re.IGNORECASE)
    return int(m.group(1)) if m else 10**9


def normalize_ruler_flag(raw: str | None) -> str:
    if raw is None:
        return ""
    val = raw.strip().lower()
    if val in {"ya", "y", "yes", "true", "1", "ada"}:
        return "ya"
    if val in {"tidak", "t", "no", "false", "0", "none"}:
        return "tidak"
    if val in {"sebagian", "partial"}:
        return "sebagian"
    return raw.strip()


def load_ruler_annotations(ruler_csv: Path | None) -> tuple[dict[str, tuple[str, str]], dict[str, tuple[str, str]]]:
    by_image: dict[str, tuple[str, str]] = {}
    by_patient: dict[str, tuple[str, str]] = {}
    if ruler_csv is None or not ruler_csv.is_file():
        return by_image, by_patient

    with ruler_csv.open("r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        for row in reader:
            flag = normalize_ruler_flag(row.get("has_ruler"))
            note = (row.get("notes") or "").strip()
            img_id = (row.get("image_id") or "").strip()
            pat_id = (row.get("patient_id") or "").strip()
            if img_id and (flag or note):
                by_image[img_id] = (flag, note)
            elif pat_id and (flag or note):
                by_patient[pat_id] = (flag, note)
    return by_image, by_patient


def discover_entries(dataset_dir: Path) -> list[dict[str, str]]:
    meta_path = dataset_dir / "metadata.jsonl"
    entries: list[dict[str, str]] = []
    if meta_path.is_file():
        with meta_path.open("r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                obj = json.loads(line)
                entries.append(
                    {
                        "patient_id": str(obj["patient_id"]),
                        "image_id": str(obj["image_id"]),
                        "image_rel_path": str(obj["image_file_name"]).replace("\\", "/"),
                        "mask_rel_path": str(obj["wound_mask_file_name"]).replace("\\", "/"),
                    }
                )
        return entries

    images_root = dataset_dir / "Images"
    masks_root = dataset_dir / "Wound_Masks"
    for patient_dir in sorted(images_root.iterdir()):
        if not patient_dir.is_dir():
            continue
        patient_id = patient_dir.name
        for img_path in sorted(patient_dir.iterdir()):
            if not img_path.is_file() or img_path.suffix.lower() not in {".jpg", ".jpeg", ".png"}:
                continue
            image_id = img_path.stem
            mask_path = masks_root / patient_id / f"{image_id}.png"
            entries.append(
                {
                    "patient_id": patient_id,
                    "image_id": image_id,
                    "image_rel_path": img_path.relative_to(dataset_dir).as_posix(),
                    "mask_rel_path": mask_path.relative_to(dataset_dir).as_posix(),
                }
            )
    return entries


def compute_mask_metrics(img_path: Path, mask_path: Path) -> tuple[int, int, int, float, int, float]:
    with Image.open(img_path) as img:
        oriented = ImageOps.exif_transpose(img)
        width_px, height_px = oriented.size

    with Image.open(mask_path) as mask_img:
        mask_l = ImageOps.exif_transpose(mask_img).convert("L")
        arr_orig = np.asarray(mask_l, dtype=np.uint8)
        wound_px_orig = int((arr_orig > MASK_THRESHOLD).sum())
        total_orig = int(arr_orig.shape[0] * arr_orig.shape[1])
        area_pct_orig = (wound_px_orig / total_orig) * 100.0 if total_orig > 0 else 0.0

        mask_256 = mask_l.resize(TARGET_SIZE, resample=Image.Resampling.NEAREST)
        arr_256 = np.asarray(mask_256, dtype=np.uint8)
        wound_px_256 = int((arr_256 > MASK_THRESHOLD).sum())
        area_pct_256 = (wound_px_256 / TOTAL_PIXELS_256) * 100.0

    return width_px, height_px, wound_px_orig, area_pct_orig, wound_px_256, area_pct_256


def aggregate_patient_ruler(records: list[ImageRecord]) -> str:
    flags = [r.has_ruler for r in records if r.has_ruler]
    if not flags:
        return "TODO"
    unique = set(flags)
    if len(flags) < len(records):
        return f"parsial ({len(flags)}/{len(records)} ditandai)"
    if unique == {"ya"}:
        return "ya"
    if unique == {"tidak"}:
        return "tidak"
    ya_count = sum(1 for f in flags if f == "ya")
    return f"sebagian ({ya_count}/{len(records)})"


def to_file_uri(path: Path) -> str:
    posix = path.resolve().as_posix()
    return "file:///" + quote(posix, safe="/:")


def build_review_html(grouped: list[tuple[str, list[ImageRecord]]], out_path: Path) -> None:
    sections: list[str] = []
    for patient_id, recs in grouped:
        in_test = " · Test set saat ini" if patient_id in CURRENT_TEST_PATIENTS else ""
        cards: list[str] = []
        for r in recs:
            uri = to_file_uri(r.image_abs_path)
            sel_ya = " selected" if r.has_ruler == "ya" else ""
            sel_tidak = " selected" if r.has_ruler == "tidak" else ""
            sel_todo = " selected" if r.has_ruler not in {"ya", "tidak"} else ""
            cards.append(
                f"""
                <div class="card" data-patient="{html.escape(patient_id)}" data-image="{html.escape(r.image_id)}">
                  <a href="{uri}" target="_blank" rel="noopener">
                    <img src="{uri}" alt="{html.escape(r.image_id)}" loading="lazy" />
                  </a>
                  <div class="meta">
                    <strong>{html.escape(r.image_id)}</strong>
                    <span>Luas mask: {r.area_pct_256:.2f}% ({r.width_px}×{r.height_px})</span>
                    <label>
                      Penggaris:
                      <select class="ruler-select">
                        <option value=""{sel_todo}>Belum ditandai</option>
                        <option value="ya"{sel_ya}>Ya (ada penggaris)</option>
                        <option value="tidak"{sel_tidak}>Tidak ada</option>
                      </select>
                    </label>
                    <input class="note-input" type="text" placeholder="Catatan opsional..." value="{html.escape(r.notes)}" />
                  </div>
                </div>
                """
            )
        sections.append(
            f"""
            <section class="patient-group" data-patient="{html.escape(patient_id)}">
              <div class="group-head">
                <h2>{html.escape(patient_id)} ({len(recs)} kunjungan{in_test})</h2>
                <div class="group-btns">
                  <button type="button" onclick="markPatient('{html.escape(patient_id)}','ya')">Semua Ya</button>
                  <button type="button" onclick="markPatient('{html.escape(patient_id)}','tidak')">Semua Tidak</button>
                </div>
              </div>
              <div class="grid">{''.join(cards)}</div>
            </section>
            """
        )

    doc = f"""<!doctype html>
<html lang="id">
<head>
  <meta charset="utf-8" />
  <title>Inventaris LUTSeg — Penandaan Penggaris Manual (141 Citra)</title>
  <style>
    body {{ font-family: system-ui, -apple-system, sans-serif; margin: 0; background: #f3f7f6; color: #0b2e33; }}
    header {{ position: sticky; top: 0; z-index: 10; background: #fff; border-bottom: 1px solid #d0e4e1; padding: 12px 20px; display: flex; justify-content: space-between; align-items: center; gap: 12px; flex-wrap: wrap; }}
    header h1 {{ margin: 0; font-size: 18px; }}
    .toolbar {{ display: flex; gap: 10px; align-items: center; flex-wrap: wrap; }}
    button {{ background: #0f766e; color: #fff; border: 0; border-radius: 999px; padding: 8px 14px; font-weight: 600; cursor: pointer; }}
    button.sec {{ background: #e2f1ee; color: #0b2e33; }}
    main {{ max-width: 1400px; margin: 0 auto; padding: 18px 20px 60px; }}
    .patient-group {{ background: #fff; border-radius: 16px; padding: 16px; margin-bottom: 18px; box-shadow: 0 4px 16px rgba(11,46,51,0.06); }}
    .group-head {{ display: flex; justify-content: space-between; align-items: center; margin-bottom: 12px; flex-wrap: wrap; gap: 8px; }}
    .group-head h2 {{ margin: 0; font-size: 16px; }}
    .group-btns {{ display: flex; gap: 6px; }}
    .group-btns button {{ background: #e6f6f4; color: #0f766e; padding: 5px 11px; font-size: 12.5px; }}
    .grid {{ display: grid; grid-template-columns: repeat(auto-fill, minmax(220px, 1fr)); gap: 12px; }}
    .card {{ border: 1px solid #d9eae7; border-radius: 12px; overflow: hidden; background: #fafdfd; display: flex; flex-direction: column; }}
    .card img {{ width: 100%; height: 180px; object-fit: cover; display: block; background: #dce9e7; }}
    .meta {{ padding: 10px; display: grid; gap: 6px; font-size: 12.5px; }}
    .meta select, .meta input {{ width: 100%; box-sizing: border-box; padding: 5px 7px; border-radius: 8px; border: 1px solid #b9d4d0; font-size: 12.5px; }}
    #progress {{ font-size: 13px; color: #365257; font-weight: 600; }}
  </style>
</head>
<body>
  <header>
    <h1>Penandaan Manual Penggaris — LUTSeg (141 Citra / 39 Pasien)</h1>
    <div class="toolbar">
      <span id="progress">0 / 141 ditandai</span>
      <button type="button" onclick="exportCsv()">Ekspor ruler_annotations.csv</button>
    </div>
  </header>
  <main>{''.join(sections)}</main>
  <script>
    const STORAGE_KEY = 'lutseg_ruler_annotations_v1';
    function updateProgress() {{
      const selects = [...document.querySelectorAll('.ruler-select')];
      const done = selects.filter(s => s.value === 'ya' || s.value === 'tidak').length;
      document.getElementById('progress').textContent = `${{done}} / ${{selects.length}} ditandai`;
    }}
    function saveState() {{
      const data = {{}};
      document.querySelectorAll('.card').forEach(card => {{
        data[card.dataset.image] = {{
          has_ruler: card.querySelector('.ruler-select').value,
          notes: card.querySelector('.note-input').value
        }};
      }});
      localStorage.setItem(STORAGE_KEY, JSON.stringify(data));
      updateProgress();
    }}
    function loadState() {{
      try {{
        const saved = JSON.parse(localStorage.getItem(STORAGE_KEY) || '{{}}');
        document.querySelectorAll('.card').forEach(card => {{
          const entry = saved[card.dataset.image];
          if (!entry) return;
          if (entry.has_ruler !== undefined && !card.querySelector('.ruler-select').value) {{
            card.querySelector('.ruler-select').value = entry.has_ruler;
          }}
          if (entry.notes && !card.querySelector('.note-input').value) {{
            card.querySelector('.note-input').value = entry.notes;
          }}
        }});
      }} catch (e) {{}}
      updateProgress();
    }}
    function markPatient(pid, val) {{
      document.querySelectorAll(`.card[data-patient="${{pid}}"] .ruler-select`).forEach(s => s.value = val);
      saveState();
    }}
    function exportCsv() {{
      const rows = [['patient_id', 'image_id', 'has_ruler', 'notes']];
      document.querySelectorAll('.card').forEach(card => {{
        const pid = card.dataset.patient;
        const iid = card.dataset.image;
        const flag = card.querySelector('.ruler-select').value;
        const note = card.querySelector('.note-input').value.replaceAll('"', '""');
        rows.push([pid, iid, flag, `"${{note}}"`]);
      }});
      const csvText = rows.map(r => r.join(',')).join('\\n');
      const blob = new Blob([csvText], {{ type: 'text/csv;charset=utf-8;' }});
      const a = document.createElement('a');
      a.href = URL.createObjectURL(blob);
      a.download = 'ruler_annotations.csv';
      a.click();
    }}
    document.addEventListener('change', saveState);
    document.addEventListener('input', saveState);
    loadState();
  </script>
</body>
</html>
"""
    out_path.write_text(doc, encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Model-free LUTSeg dataset inventory (per image and per patient)."
    )
    parser.add_argument(
        "--dataset-dir",
        type=Path,
        default=DEFAULT_DATASET_DIR,
        help="Path to the LUTSeg dataset root directory.",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=DEFAULT_OUTPUT_DIR,
        help="Directory to write CSV, Markdown, and HTML outputs.",
    )
    parser.add_argument(
        "--ruler-csv",
        type=Path,
        default=None,
        help="Optional CSV containing manual ruler annotations (image_id/patient_id, has_ruler, notes).",
    )
    args = parser.parse_args()

    dataset_dir: Path = args.dataset_dir
    output_dir: Path = args.output_dir
    output_dir.mkdir(parents=True, exist_ok=True)

    if not dataset_dir.is_dir():
        raise FileNotFoundError(f"Dataset directory tidak ditemukan: {dataset_dir}")

    ruler_by_image, ruler_by_patient = load_ruler_annotations(args.ruler_csv)
    raw_entries = discover_entries(dataset_dir)
    if not raw_entries:
        raise RuntimeError(f"Tidak ada citra ditemukan di {dataset_dir}")

    records: list[ImageRecord] = []
    missing_masks: list[str] = []

    for entry in raw_entries:
        img_abs = dataset_dir / entry["image_rel_path"]
        mask_abs = dataset_dir / entry["mask_rel_path"]
        if not img_abs.is_file():
            raise FileNotFoundError(f"Citra tidak ditemukan: {img_abs}")
        if not mask_abs.is_file():
            missing_masks.append(entry["image_id"])
            continue

        w, h, px_orig, pct_orig, px_256, pct_256 = compute_mask_metrics(img_abs, mask_abs)
        img_id = entry["image_id"]
        pat_id = entry["patient_id"]
        flag, note = ruler_by_image.get(img_id, ruler_by_patient.get(pat_id, ("", "")))

        records.append(
            ImageRecord(
                patient_id=pat_id,
                visit_order=extract_visit_order(img_id),
                image_id=img_id,
                image_rel_path=entry["image_rel_path"],
                mask_rel_path=entry["mask_rel_path"],
                image_abs_path=img_abs,
                width_px=w,
                height_px=h,
                wound_px_orig=px_orig,
                area_pct_orig=pct_orig,
                wound_px_256=px_256,
                area_pct_256=pct_256,
                has_ruler=flag,
                notes=note,
            )
        )

    if missing_masks:
        raise FileNotFoundError(f"Mask hilang untuk {len(missing_masks)} citra: {missing_masks[:5]}")

    records.sort(key=lambda r: (extract_patient_num(r.patient_id), r.visit_order, r.image_id))

    # 1. Write per-image CSV
    per_image_csv = output_dir / "dataset_inventory_per_image.csv"
    with per_image_csv.open("w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(
            [
                "patient_id",
                "visit_order",
                "image_id",
                "width_px",
                "height_px",
                "wound_px_orig",
                "area_pct_orig",
                "wound_px_256",
                "area_pct_256",
                "has_ruler",
                "notes",
                "image_rel_path",
                "mask_rel_path",
            ]
        )
        for r in records:
            writer.writerow(
                [
                    r.patient_id,
                    r.visit_order,
                    r.image_id,
                    r.width_px,
                    r.height_px,
                    r.wound_px_orig,
                    f"{r.area_pct_orig:.4f}",
                    r.wound_px_256,
                    f"{r.area_pct_256:.4f}",
                    r.has_ruler,
                    r.notes,
                    r.image_rel_path,
                    r.mask_rel_path,
                ]
            )

    # Group by patient
    grouped_map: dict[str, list[ImageRecord]] = {}
    for r in records:
        grouped_map.setdefault(r.patient_id, []).append(r)
    grouped = sorted(grouped_map.items(), key=lambda kv: extract_patient_num(kv[0]))

    # 2. Write per-patient CSV + Markdown
    per_patient_csv = output_dir / "dataset_inventory_per_patient.csv"
    per_patient_md = output_dir / "dataset_inventory_per_patient.md"

    patient_rows: list[dict[str, object]] = []
    for patient_id, recs in grouped:
        areas = [r.area_pct_256 for r in recs]
        series_str = ", ".join(f"T{r.visit_order}:{r.area_pct_256:.2f}%" for r in recs)
        patient_rows.append(
            {
                "patient_id": patient_id,
                "n_visits": len(recs),
                "has_ruler": aggregate_patient_ruler(recs),
                "min_area_pct_256": min(areas),
                "max_area_pct_256": max(areas),
                "mean_area_pct_256": statistics.fmean(areas),
                "first_area_pct_256": areas[0],
                "last_area_pct_256": areas[-1],
                "area_series_256": series_str,
                "in_current_test_set": "ya" if patient_id in CURRENT_TEST_PATIENTS else "tidak",
            }
        )

    with per_patient_csv.open("w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(
            [
                "patient_id",
                "n_visits",
                "has_ruler",
                "min_area_pct_256",
                "max_area_pct_256",
                "mean_area_pct_256",
                "first_area_pct_256",
                "last_area_pct_256",
                "area_series_256",
                "in_current_test_set",
            ]
        )
        for row in patient_rows:
            writer.writerow(
                [
                    row["patient_id"],
                    row["n_visits"],
                    row["has_ruler"],
                    f"{row['min_area_pct_256']:.4f}",
                    f"{row['max_area_pct_256']:.4f}",
                    f"{row['mean_area_pct_256']:.4f}",
                    f"{row['first_area_pct_256']:.4f}",
                    f"{row['last_area_pct_256']:.4f}",
                    row["area_series_256"],
                    row["in_current_test_set"],
                ]
            )

    all_areas = [r.area_pct_256 for r in records]
    md_lines = [
        "# Inventaris Dataset LUTSeg per Pasien (Model-Free)",
        "",
        f"- **Lokasi Dataset**: `{dataset_dir}`",
        f"- **Total Pasien**: `{len(grouped)}` pasien",
        f"- **Total Citra**: `{len(records)}` citra (0 mask hilang, tanpa memuat model ML)",
        f"- **Distribusi Luas Luka (Mask 256×256)**: min `{min(all_areas):.2f}%`, median `{statistics.median(all_areas):.2f}%`, mean `{statistics.fmean(all_areas):.2f}%`, max `{max(all_areas):.2f}%`",
        "- **Penandaan Penggaris**: isi manual melalui `dataset_ruler_review.html` (ekspor `ruler_annotations.csv`) atau langsung di `dataset_inventory_per_image.csv`, lalu jalankan ulang `python ml/src/inventory_dataset.py --ruler-csv <file.csv>`.",
        "",
        "| Pasien | Kunjungan | Penggaris | Min (%) | Mean (%) | Max (%) | Rincian Rasio Luas Luka per Kunjungan (256×256) | Test Set Saat Ini |",
        "|:-------|----------:|:----------|--------:|---------:|--------:|:------------------------------------------------|:-----------------:|",
    ]
    for row in patient_rows:
        md_lines.append(
            f"| `{row['patient_id']}` | {row['n_visits']} | {row['has_ruler']} | "
            f"{row['min_area_pct_256']:.2f} | {row['mean_area_pct_256']:.2f} | {row['max_area_pct_256']:.2f} | "
            f"{row['area_series_256']} | {row['in_current_test_set']} |"
        )
    per_patient_md.write_text("\n".join(md_lines) + "\n", encoding="utf-8")

    # 3. Write HTML visual gallery for manual ruler tagging
    review_html = output_dir / "dataset_ruler_review.html"
    build_review_html(grouped, review_html)

    print(f"Inventaris selesai (model-free): {len(grouped)} pasien, {len(records)} citra, 0 mask hilang.")
    print(f"  - Per citra   : {per_image_csv}")
    print(f"  - Per pasien  : {per_patient_csv}")
    print(f"  - Tabel MD    : {per_patient_md}")
    print(f"  - Galeri HTML : {review_html}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
