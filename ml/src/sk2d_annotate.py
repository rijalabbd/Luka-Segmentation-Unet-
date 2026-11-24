import argparse
import csv
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from PIL import Image

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_DATASET_DIR = Path(r"C:\kuliah\projek akhir\luka proto\dataset")
DEFAULT_OUT_CSV = REPO_ROOT / "ml" / "experiments" / "sk2" / "sk2d_calibration_points.csv"
TARGET_IMAGES = [
    ("Patient_15", "P15T_1"),
    ("Patient_15", "P15T_2"),
    ("Patient_17", "P17T_1"),
    ("Patient_17", "P17T_2"),
    ("Patient_18", "P18T_1"),
    ("Patient_18", "P18T_2"),
]
CSV_FIELDS = ["citra", "x1", "y1", "x2", "y2", "jarak_cm"]


def find_target_images(dataset_dir: Path) -> List[Dict[str, object]]:
    images_dir = Path(dataset_dir) / "Images"
    items: List[Dict[str, object]] = []
    for pat, iid in TARGET_IMAGES:
        matches = sorted((images_dir / pat).glob(f"{iid}.*"))
        if not matches:
            raise FileNotFoundError(f"Citra {iid} tidak ditemukan di {images_dir / pat}")
        with Image.open(matches[0]) as im:
            w, h = im.size
        items.append({"patient_id": pat, "image_id": iid, "path": matches[0], "width": w, "height": h})
    return items


def _has_opencv_gui() -> bool:
    try:
        import cv2

        info = cv2.getBuildInformation()
        return "GUI:                           NONE" not in info
    except Exception:
        return False


def _annotate_opencv(item: Dict[str, object]) -> Optional[Tuple[float, float, float, float, float]]:
    import cv2

    img_full = cv2.imread(str(item["path"]))
    h, w = img_full.shape[:2]
    points: List[Tuple[float, float]] = []
    zoom = 1.0
    vx, vy = 0.0, 0.0
    win = f"SK-2d Kalibrasi: {item['image_id']} ({w}x{h})"

    def _view_rect() -> Tuple[int, int, int, int]:
        vw = max(64, int(round(w / zoom)))
        vh = max(64, int(round(h / zoom)))
        x0 = int(max(0, min(w - vw, round(vx))))
        y0 = int(max(0, min(h - vh, round(vy))))
        return x0, y0, vw, vh

    def _on_mouse(event: int, x: int, y: int, flags: int, _param: object) -> None:
        nonlocal zoom, vx, vy
        x0, y0, vw, vh = _view_rect()
        disp_w, disp_h = min(1100, vw), min(850, vh)
        ox = x0 + (x / max(disp_w, 1)) * vw
        oy = y0 + (y / max(disp_h, 1)) * vh
        if event == cv2.EVENT_LBUTTONDOWN and len(points) < 2:
            points.append((round(ox, 2), round(oy, 2)))
        elif event == cv2.EVENT_MOUSEWHEEL:
            zoom = max(1.0, min(10.0, zoom * (1.25 if flags > 0 else 0.8)))
            nv_w, nv_h = w / zoom, h / zoom
            vx = ox - nv_w / 2.0
            vy = oy - nv_h / 2.0

    cv2.namedWindow(win, cv2.WINDOW_NORMAL)
    cv2.setMouseCallback(win, _on_mouse)

    while True:
        x0, y0, vw, vh = _view_rect()
        crop = img_full[y0 : y0 + vh, x0 : x0 + vw].copy()
        for px, py in points:
            ix, iy = int(round(px - x0)), int(round(py - y0))
            cv2.circle(crop, (ix, iy), max(3, int(round(6 / zoom))), (0, 255, 0), -1)
        if len(points) == 2:
            p1 = (int(round(points[0][0] - x0)), int(round(points[0][1] - y0)))
            p2 = (int(round(points[1][0] - x0)), int(round(points[1][1] - y0)))
            cv2.line(crop, p1, p2, (0, 255, 255), max(1, int(round(2 / zoom))))
        cv2.putText(
            crop,
            "Klik 2 titik | Wheel/+/-:Zoom | R:Reset | Enter:Simpan | Q:Batal",
            (10, 26),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.55,
            (255, 255, 0),
            2,
        )
        cv2.imshow(win, crop)
        key = cv2.waitKey(30) & 0xFF
        if key in (ord("r"), ord("R")):
            points.clear()
        elif key in (ord("+"), ord("=")):
            zoom = min(10.0, zoom * 1.25)
        elif key in (ord("-"), ord("_")):
            zoom = max(1.0, zoom * 0.8)
        elif key in (ord("q"), 27):
            cv2.destroyWindow(win)
            return None
        elif key in (13, 10) and len(points) == 2:
            raw = input(f"Masukkan jarak fisik (cm) untuk {item['image_id']}: ").strip()
            jarak_cm = float(raw)
            if jarak_cm <= 0:
                print("jarak_cm harus > 0.")
                continue
            cv2.destroyWindow(win)
            return points[0][0], points[0][1], points[1][0], points[1][1], jarak_cm


def _annotate_mpl(item: Dict[str, object]) -> Optional[Tuple[float, float, float, float, float]]:
    import matplotlib.pyplot as plt
    from tkinter import simpledialog
    import numpy as np

    img_rgb = np.array(Image.open(item["path"]).convert("RGB"))
    h, w = img_rgb.shape[:2]
    points: List[Tuple[float, float]] = []
    result: List[Optional[Tuple[float, float, float, float, float]]] = [None]

    fig, ax = plt.subplots(figsize=(9, 8))
    ax.imshow(img_rgb)
    title = (
        f"{item['image_id']} ({w}x{h}) | Klik 2 titik di penggaris | "
        "Scroll/+/-:Zoom | Toolbar Pan | R:Reset | Enter:Input cm | Q:Batal"
    )
    ax.set_title(title, fontsize=10)
    pts_artist, = ax.plot([], [], "go", markersize=8)
    line_artist, = ax.plot([], [], "y-", linewidth=2)

    def _redraw() -> None:
        if points:
            pts_artist.set_data([p[0] for p in points], [p[1] for p in points])
        else:
            pts_artist.set_data([], [])
        if len(points) == 2:
            line_artist.set_data([points[0][0], points[1][0]], [points[0][1], points[1][1]])
        else:
            line_artist.set_data([], [])
        fig.canvas.draw_idle()

    def _on_click(event) -> None:
        if event.inaxes != ax or event.button != 1 or fig.canvas.toolbar.mode != "":
            return
        if event.xdata is None or event.ydata is None or len(points) >= 2:
            return
        points.append((round(float(event.xdata), 2), round(float(event.ydata), 2)))
        _redraw()

    def _apply_zoom(cx: float, cy: float, scale: float) -> None:
        xlim, ylim = ax.get_xlim(), ax.get_ylim()
        new_w = min(w, max(32.0, abs(xlim[1] - xlim[0]) * scale))
        new_h = min(h, max(32.0, abs(ylim[0] - ylim[1]) * scale))
        ax.set_xlim(max(-0.5, cx - new_w / 2), min(w - 0.5, cx + new_w / 2))
        ax.set_ylim(min(h - 0.5, cy + new_h / 2), max(-0.5, cy - new_h / 2))
        fig.canvas.draw_idle()

    def _on_scroll(event) -> None:
        if event.inaxes != ax or event.xdata is None or event.ydata is None:
            return
        _apply_zoom(float(event.xdata), float(event.ydata), 0.8 if event.button == "up" else 1.25)

    def _on_key(event) -> None:
        if event.key in ("r", "R"):
            points.clear()
            ax.set_xlim(-0.5, w - 0.5)
            ax.set_ylim(h - 0.5, -0.5)
            _redraw()
        elif event.key in ("+", "="):
            xlim, ylim = ax.get_xlim(), ax.get_ylim()
            _apply_zoom((xlim[0] + xlim[1]) / 2.0, (ylim[0] + ylim[1]) / 2.0, 0.8)
        elif event.key in ("-", "_"):
            xlim, ylim = ax.get_xlim(), ax.get_ylim()
            _apply_zoom((xlim[0] + xlim[1]) / 2.0, (ylim[0] + ylim[1]) / 2.0, 1.25)
        elif event.key in ("q", "escape"):
            plt.close(fig)
        elif event.key == "enter" and len(points) == 2:
            jarak = simpledialog.askfloat(
                "Jarak Penggaris",
                f"Masukkan jarak fisik (cm) antara 2 titik pada {item['image_id']}:",
                minvalue=0.01,
                maxvalue=50.0,
                parent=fig.canvas.get_tk_widget(),
            )
            if jarak is not None:
                result[0] = (points[0][0], points[0][1], points[1][0], points[1][1], float(jarak))
                plt.close(fig)

    fig.canvas.mpl_connect("button_press_event", _on_click)
    fig.canvas.mpl_connect("scroll_event", _on_scroll)
    fig.canvas.mpl_connect("key_press_event", _on_key)
    plt.show()
    return result[0]


def main() -> None:
    parser = argparse.ArgumentParser(description="Interactive SK-2d ruler calibration annotator.")
    parser.add_argument("--dataset-dir", type=Path, default=DEFAULT_DATASET_DIR)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT_CSV)
    parser.add_argument("--overwrite", action="store_true", default=False)
    parser.add_argument("--dry-run", action="store_true", default=False)
    args = parser.parse_args()

    items = find_target_images(args.dataset_dir)
    if args.dry_run:
        gui = "opencv" if _has_opencv_gui() else "matplotlib_tk"
        print(f"DRY RUN OK ({gui}) | target={len(items)} citra -> {args.out}")
        for it in items:
            print(f"  {it['image_id']}: {it['width']}x{it['height']} ({it['path']})")
        return

    existing: Dict[str, Dict[str, str]] = {}
    if args.out.is_file() and not args.overwrite:
        with open(args.out, "r", encoding="utf-8") as f:
            existing = {row["citra"]: row for row in csv.DictReader(f)}

    annotator = _annotate_opencv if _has_opencv_gui() else _annotate_mpl
    for it in items:
        cid = str(it["image_id"])
        if cid in existing:
            print(f"SKIP {cid} (sudah ada di {args.out})")
            continue
        res = annotator(it)
        if res is None:
            print(f"Berhenti di {cid} (dibatalkan pengguna).")
            break
        x1, y1, x2, y2, cm = res
        existing[cid] = {
            "citra": cid,
            "x1": f"{x1:.2f}",
            "y1": f"{y1:.2f}",
            "x2": f"{x2:.2f}",
            "y2": f"{y2:.2f}",
            "jarak_cm": f"{cm:g}",
        }
        args.out.parent.mkdir(parents=True, exist_ok=True)
        with open(args.out, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=CSV_FIELDS)
            writer.writeheader()
            for _, tid in TARGET_IMAGES:
                if tid in existing:
                    writer.writerow(existing[tid])
        print(f"SAVED {cid}: ({x1:.2f}, {y1:.2f}) -> ({x2:.2f}, {y2:.2f}) = {cm:g} cm")


if __name__ == "__main__":
    main()
