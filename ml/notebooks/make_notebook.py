import json
from pathlib import Path
from typing import Dict, List

REPO_ROOT = Path(__file__).resolve().parents[2]
OUT_NOTEBOOK = Path(__file__).resolve().parent / "train_colab.ipynb"

EMBED_FILES = [
    ("backend/app/services/unet_model.py", "ml/src/unet_model.py"),
    ("ml/src/losses.py", "ml/src/losses.py"),
    ("ml/src/metrics.py", "ml/src/metrics.py"),
    ("ml/src/data.py", "ml/src/data.py"),
    ("ml/src/models.py", "ml/src/models.py"),
    ("ml/src/evaluate.py", "ml/src/evaluate.py"),
    ("ml/src/train.py", "ml/src/train.py"),
    ("ml/src/run_sk1.py", "ml/src/run_sk1.py"),
    ("ml/src/aggregate.py", "ml/src/aggregate.py"),
    ("ml/data/splits/split_v2.json", "ml/data/splits/split_v2.json"),
]


def _md_cell(source: str) -> Dict:
    return {
        "cell_type": "markdown",
        "metadata": {},
        "source": [line + "\n" for line in source.splitlines()],
    }


def _code_cell(source: str) -> Dict:
    lines = source.splitlines()
    return {
        "cell_type": "code",
        "execution_count": None,
        "metadata": {},
        "outputs": [],
        "source": [
            line + ("\n" if idx < len(lines) - 1 else "")
            for idx, line in enumerate(lines)
        ],
    }


def build_notebook() -> Dict:
    cells: List[Dict] = []

    cells.append(
        _md_cell(
            "# WoundAI — SK-1 Ablation Matrix Training (Colab Standalone)\n\n"
            "Prasyarat di Google Drive sebelum Run All:\n"
            "- Unggah arsip dataset (berisi folder `Images/` dan `Wound_Masks/`) ke `MyDrive/woundai/dataset.zip`.\n"
            "- Hasil per run akan disimpan otomatis ke `MyDrive/woundai/experiments/` (aman dilanjutkan bila sesi terputus)."
        )
    )

    cells.append(
        _code_cell(
            "import torch, sys\n"
            "!nvidia-smi\n"
            "print('Python:', sys.version.split()[0])\n"
            "print('PyTorch:', torch.__version__, '| CUDA:', torch.cuda.is_available())\n"
            "if torch.cuda.is_available():\n"
            "    print('GPU:', torch.cuda.get_device_name(0))\n"
            "else:\n"
            "    raise RuntimeError('Aktifkan GPU runtime di Colab (Runtime -> Change runtime type -> T4 GPU).')"
        )
    )

    cells.append(
        _code_cell(
            "from pathlib import Path\n"
            "import os, zipfile\n"
            "from google.colab import drive\n\n"
            "drive.mount('/content/drive')\n"
            "DRIVE_ROOT = Path('/content/drive/MyDrive/woundai')\n"
            "ZIP_PATH = DRIVE_ROOT / 'dataset.zip'\n"
            "EXP_DIR = DRIVE_ROOT / 'experiments'\n"
            "EXP_DIR.mkdir(parents=True, exist_ok=True)\n\n"
            "if not ZIP_PATH.exists():\n"
            "    raise FileNotFoundError(\n"
            "        f'Dataset zip tidak ditemukan di {ZIP_PATH}. '\n"
            "        'Unggah dataset.zip (berisi folder Images/ dan Wound_Masks/) ke MyDrive/woundai/dataset.zip lalu jalankan ulang.'\n"
            "    )\n\n"
            "EXTRACT_ROOT = Path('/content/dataset')\n"
            "candidates = [p.parent for p in EXTRACT_ROOT.rglob('Wound_Masks') if (p.parent / 'Images').is_dir()] if EXTRACT_ROOT.exists() else []\n"
            "if not candidates:\n"
            "    EXTRACT_ROOT.mkdir(parents=True, exist_ok=True)\n"
            "    with zipfile.ZipFile(ZIP_PATH, 'r') as zf:\n"
            "        zf.extractall(EXTRACT_ROOT)\n"
            "    candidates = [p.parent for p in EXTRACT_ROOT.rglob('Wound_Masks') if (p.parent / 'Images').is_dir()]\n"
            "if not candidates:\n"
            "    raise FileNotFoundError(f'Folder Images/ dan Wound_Masks/ tidak ditemukan di dalam {EXTRACT_ROOT}')\n"
            "DATASET_DIR = candidates[0]\n"
            "os.environ['WOUNDAI_DATASET_DIR'] = str(DATASET_DIR)\n"
            "os.environ['WOUNDAI_EXP_DIR'] = str(EXP_DIR)\n"
            "print('Dataset siap:', DATASET_DIR, '| Masks:', len(list((DATASET_DIR / 'Wound_Masks').rglob('*.png'))))\n"
            "print('Experiments dir:', EXP_DIR)"
        )
    )

    cells.append(
        _code_cell(
            "%cd /content\n"
            "!mkdir -p ml/src ml/data/splits"
        )
    )

    for src_rel, dst_rel in EMBED_FILES:
        src_path = REPO_ROOT / src_rel
        content = src_path.read_text(encoding="utf-8").rstrip("\r\n")
        cells.append(_code_cell(f"%%writefile {dst_rel}\n{content}"))

    cells.append(
        _code_cell(
            "!python ml/src/run_sk1.py \\\n"
            "  --dataset-dir \"$WOUNDAI_DATASET_DIR\" \\\n"
            "  --out-dir \"$WOUNDAI_EXP_DIR\" \\\n"
            "  --split v2 \\\n"
            "  --split-file ml/data/splits/split_v2.json"
        )
    )

    cells.append(
        _code_cell(
            "import os\n"
            "from pathlib import Path\n"
            "from IPython.display import Markdown, display\n"
            "!python ml/src/aggregate.py --experiments-dir \"$WOUNDAI_EXP_DIR\"\n"
            "summary_md = Path(os.environ['WOUNDAI_EXP_DIR']) / 'sk1_summary.md'\n"
            "if summary_md.exists():\n"
            "    display(Markdown(summary_md.read_text(encoding='utf-8')))"
        )
    )

    return {
        "nbformat": 4,
        "nbformat_minor": 5,
        "metadata": {
            "kernelspec": {
                "display_name": "Python 3",
                "language": "python",
                "name": "python3",
            },
            "language_info": {"name": "python", "version": "3.11"},
            "accelerator": "GPU",
        },
        "cells": cells,
    }


def main() -> None:
    OUT_NOTEBOOK.parent.mkdir(parents=True, exist_ok=True)
    nb = build_notebook()
    OUT_NOTEBOOK.write_text(json.dumps(nb, indent=1), encoding="utf-8")
    print(f"Generated {OUT_NOTEBOOK} ({len(nb['cells'])} cells)")


if __name__ == "__main__":
    main()
