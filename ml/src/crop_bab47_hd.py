import csv
from pathlib import Path
from PIL import Image, ImageOps
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

IN_DIR = Path(r"c:\kuliah\random\test\ml\experiments\sk4\screenshots_hd")
CSV_P = Path(r"c:\kuliah\random\test\ml\experiments\benchmark_v2_512\reports\benchmark_per_image.csv")
CHART_OUT = Path(r"c:\kuliah\random\test\ml\experiments\benchmark_v2_512\reports\pac_patient10_winner_hd.png")


def detect_bg(rgb: Image.Image):
    w, h = rgb.size
    return rgb.getpixel((12, h - 12))


def is_bg_pixel(c, bg, tol=16):
    return abs(c[0] - bg[0]) + abs(c[1] - bg[1]) + abs(c[2] - bg[2]) <= tol


def crop_bottom(rgb: Image.Image, pad=36, max_h=None):
    bg = detect_bg(rgb)
    w, h = rgb.size
    px = rgb.load()
    last_y = h - 1
    for y in range(h - 1, 0, -1):
        row_hit = False
        for x in range(0, w, 6):
            if not is_bg_pixel(px[x, y], bg):
                row_hit = True
                break
        if row_hit:
            last_y = min(h, y + pad)
            break
    if max_h is not None:
        last_y = min(last_y, max_h)
    return rgb.crop((0, 0, w, last_y))


def crop_horiz_tight(rgb: Image.Image, skip_top=180, pad_x=60, min_w=1750):
    """Tightly trim empty side warm-linen margins below the navbar while keeping full centered UI width."""
    bg = detect_bg(rgb)
    w, h = rgb.size
    px = rgb.load()
    x_min, x_max = w, 0
    for y in range(skip_top, h, 4):
        for x in range(0, w, 6):
            if not is_bg_pixel(px[x, y], bg, tol=14):
                if x < x_min:
                    x_min = x
                if x > x_max:
                    x_max = x
    if x_min >= x_max:
        return rgb
    x1 = max(0, x_min - pad_x)
    x2 = min(w, x_max + pad_x)
    # Keep symmetrical width >= min_w so navbar/cards look balanced
    cur_w = x2 - x1
    if cur_w < min_w and min_w <= w:
        extra = (min_w - cur_w) // 2
        x1 = max(0, x1 - extra)
        x2 = min(w, x2 + extra)
    return rgb.crop((x1, 0, x2, h))


def add_border(im: Image.Image, color=(203, 213, 225), border=3):
    return ImageOps.expand(im.convert("RGB"), border=border, fill=color)


def save_shot(raw_name, out_name, mode="desktop", max_h=None, trim_x=True):
    src = IN_DIR / raw_name
    im = Image.open(src).convert("RGB")
    if mode == "desktop":
        im = crop_bottom(im, pad=40, max_h=max_h)
        if trim_x:
            im = crop_horiz_tight(im, skip_top=220, pad_x=56, min_w=1920)
    elif mode == "element":
        # Element captures already tightly cropped to #tabsCard — just subtle crisp border
        pass
    elif mode == "mobile":
        pass
    im = add_border(im, border=3 if mode != "mobile" else 4)
    out = IN_DIR / out_name
    im.save(out, optimize=True)
    print(f"SAVED {out_name}: {im.size[0]}x{im.size[1]} px")


def render_pac_patient10_hd():
    # Compute mean pred area (%) across 3 seeds of resnext50_unet + tta vs ground truth
    rows = []
    with CSV_P.open(encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if r["arch"] == "resnext50_unet" and r["mode"] == "tta" and r["patient"] == "Patient_10":
                rows.append(r)
    by_id = {}
    for r in rows:
        iid = r["id"]
        by_id.setdefault(iid, {"gt": [], "pred": []})
        by_id[iid]["gt"].append(float(r["gt_px"]) / 262144.0 * 100.0)
        by_id[iid]["pred"].append(float(r["pred_px"]) / 262144.0 * 100.0)

    ids = sorted(by_id.keys())
    gt_vals = [sum(by_id[i]["gt"]) / len(by_id[i]["gt"]) for i in ids]
    pred_vals = [sum(by_id[i]["pred"]) / len(by_id[i]["pred"]) for i in ids]

    plt.rcParams.update({
        "font.family": "DejaVu Sans",
        "font.size": 10,
        "axes.titlesize": 11.5,
        "axes.labelsize": 10,
    })
    fig, ax = plt.subplots(figsize=(6.8, 3.45), dpi=300)
    ax.plot(ids, gt_vals, "-o", color="#111827", linewidth=2.0, markersize=6, label="Ground Truth")
    ax.plot(ids, pred_vals, "-s", color="#C25E28", linewidth=2.0, markersize=6, label="Pred resnext50_unet")
    ax.set_title("Luas Relatif Longitudinal Patient_10 (GT vs resnext50_unet)", pad=10, fontweight="bold")
    ax.set_ylabel("Luas (% Citra)")
    ax.grid(True, linestyle="--", alpha=0.45, color="#94A3B8")
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.legend(frameon=True, facecolor="white", edgecolor="#CBD5E1", loc="upper right")
    plt.tight_layout()
    fig.savefig(CHART_OUT, dpi=300, facecolor="white", bbox_inches="tight", pad_inches=0.12)
    plt.close(fig)

    with Image.open(CHART_OUT) as im:
        print(f"SAVED {CHART_OUT.name}: {im.size[0]}x{im.size[1]} px (300 DPI)")
        print("  GT%:", [round(v, 2) for v in gt_vals])
        print("  PR%:", [round(v, 2) for v in pred_vals])


def main():
    # Narrative tab cards (already element-cropped 2x Retina)
    save_shot("f6_clinician_hd.png", "f6_clinician_hd_framed.png", mode="element")
    save_shot("f6_patient_hd.png", "f6_patient_hd_framed.png", mode="element")
    save_shot("f12_fallback_hd.png", "f12_fallback_hd_framed.png", mode="element")

    # Individual desktop shots (Retina 2x, tight margins, zero downscale)
    save_shot("f1_register_hd_raw.png", "f1_register_hd.png", mode="desktop", max_h=2040, trim_x=False)
    save_shot("f2_search_hd_raw.png", "f2_search_hd.png", mode="desktop", max_h=1180, trim_x=False)
    save_shot("f11_invalid_hd_raw.png", "f11_invalid_hd.png", mode="desktop", max_h=1580, trim_x=False)
    save_shot("f3_upload_hd_raw.png", "f3_upload_hd.png", mode="desktop", max_h=2400, trim_x=False)
    save_shot("f3_draft_hd_raw.png", "f3_draft_hd.png", mode="desktop", max_h=2500, trim_x=False)
    save_shot("f5_baseline_hd_raw.png", "f5_baseline_hd.png", mode="desktop", max_h=2600, trim_x=False)
    save_shot("f7_calibration_hd_raw.png", "f7_calibration_hd.png", mode="desktop", max_h=3400, trim_x=False)
    save_shot("f6_followup_hd_raw.png", "f6_followup_hd.png", mode="desktop", max_h=2900, trim_x=False)
    save_shot("f8_history_hd_raw.png", "f8_history_hd.png", mode="desktop", max_h=2900, trim_x=False)

    # Individual mobile shots (375x812 @ 2x = 750x1624)
    save_shot("f6_mobile_hd_raw.png", "f6_mobile_hd.png", mode="mobile")
    save_shot("f8_mobile_hd_raw.png", "f8_mobile_hd.png", mode="mobile")

    # 300 DPI Gambar 4.5 re-render
    render_pac_patient10_hd()


if __name__ == "__main__":
    main()
