from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, ImageOps

SHOTS = Path(r"c:\kuliah\random\test\ml\experiments\sk4\screenshots")


def load_font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    candidates = [
        r"C:\Windows\Fonts\segoeuib.ttf" if bold else r"C:\Windows\Fonts\segoeui.ttf",
        r"C:\Windows\Fonts\arialbd.ttf" if bold else r"C:\Windows\Fonts\arial.ttf",
    ]
    for p in candidates:
        if Path(p).exists():
            return ImageFont.truetype(p, size=size)
    return ImageFont.load_default()


def trim_bottom_whitespace(img: Image.Image, pad: int = 24) -> Image.Image:
    """Trim uniform near-white/linen blank margin from the bottom only."""
    rgb = img.convert("RGB")
    w, h = rgb.size
    px = rgb.load()
    # Reference background color from bottom-left corner
    bg = px[10, h - 10]
    def is_bg(c):
        return abs(c[0] - bg[0]) + abs(c[1] - bg[1]) + abs(c[2] - bg[2]) <= 18
    last_y = h - 1
    for y in range(h - 1, 0, -1):
        row_has_content = False
        for x in range(0, w, 4):
            if not is_bg(px[x, y]):
                row_has_content = True
                break
        if row_has_content:
            last_y = min(h, y + pad)
            break
    return rgb.crop((0, 0, w, last_y))


def add_frame(img: Image.Image, border_color=(203, 213, 225), border=2) -> Image.Image:
    return ImageOps.expand(img.convert("RGB"), border=border, fill=border_color)


def compose_vertical_3(items, out_path: Path, target_w=1100, gap=24, pad=20):
    """Stack 3 cropped panels vertically with crisp (a)/(b)/(c) labels."""
    font = load_font(22, bold=True)
    rendered = []
    for path, label in items:
        im = Image.open(path).convert("RGB")
        scale = target_w / im.width
        im = im.resize((target_w, round(im.height * scale)), Image.Resampling.LANCZOS)
        im = add_frame(im, border_color=(203, 213, 225), border=2)
        rendered.append((im, label))

    label_h = 34
    total_w = target_w + 4 + pad * 2
    total_h = pad * 2 + sum(im.height + label_h for im, _ in rendered) + gap * (len(rendered) - 1)
    canvas = Image.new("RGB", (total_w, total_h), (255, 255, 255))
    draw = ImageDraw.Draw(canvas)

    y = pad
    for im, label in rendered:
        draw.text((pad, y + 2), label, fill=(15, 23, 42), font=font)
        y += label_h
        canvas.paste(im, (pad, y))
        y += im.height + gap

    canvas.save(out_path, optimize=True)
    print(f"SAVED {out_path.name}: {canvas.size[0]}x{canvas.size[1]}")


def compose_side_by_side(left_path: Path, left_label: str, right_path: Path, right_label: str, out_path: Path, panel_w=820, gap=26, pad=20, max_crop_h=None):
    font = load_font(22, bold=True)
    im_l = trim_bottom_whitespace(Image.open(left_path))
    im_r = trim_bottom_whitespace(Image.open(right_path))
    if max_crop_h:
        im_l = im_l.crop((0, 0, im_l.width, min(im_l.height, max_crop_h)))
        im_r = im_r.crop((0, 0, im_r.width, min(im_r.height, max_crop_h)))

    def fit_w(im):
        s = panel_w / im.width
        return im.resize((panel_w, round(im.height * s)), Image.Resampling.LANCZOS)

    l_res = add_frame(fit_w(im_l))
    r_res = add_frame(fit_w(im_r))
    panel_h = max(l_res.height, r_res.height)
    label_h = 38

    total_w = pad * 2 + l_res.width + gap + r_res.width
    total_h = pad * 2 + panel_h + label_h
    canvas = Image.new("RGB", (total_w, total_h), (255, 255, 255))
    draw = ImageDraw.Draw(canvas)

    x1 = pad
    x2 = pad + l_res.width + gap
    canvas.paste(l_res, (x1, pad))
    canvas.paste(r_res, (x2, pad))

    # Center labels below each panel
    for x, w, label in ((x1, l_res.width, left_label), (x2, r_res.width, right_label)):
        bbox = draw.textbbox((0, 0), label, font=font)
        tw = bbox[2] - bbox[0]
        draw.text((x + (w - tw) // 2, pad + panel_h + 10), label, fill=(15, 23, 42), font=font)

    canvas.save(out_path, optimize=True)
    print(f"SAVED {out_path.name}: {canvas.size[0]}x{canvas.size[1]}")


def crop_invalid(src: Path, out_path: Path, max_h=780):
    im = Image.open(src).convert("RGB")
    im = trim_bottom_whitespace(im, pad=28)
    if im.height > max_h:
        im = im.crop((0, 0, im.width, max_h))
    im = add_frame(im, border_color=(203, 213, 225), border=2)
    im.save(out_path, optimize=True)
    print(f"SAVED {out_path.name}: {im.size[0]}x{im.size[1]}")


def main():
    compose_vertical_3(
        [
            (SHOTS / "f6_clinician_card.png", "(a) Tab Catatan Klinis pada kunjungan lanjutan (F6)"),
            (SHOTS / "f6_patient_card.png", "(b) Tab Penjelasan untuk Pasien dan panduan perawatan (F6)"),
            (SHOTS / "f12_fallback_card.png", "(c) Mode fallback templat sistem saat layanan LLM tidak tersedia (F12)"),
        ],
        SHOTS / "sk4_fig49_narrative_dual_fallback.png",
    )

    compose_side_by_side(
        SHOTS / "f1_register_1280.png",
        "(a) Formulir pasien baru dan informed consent (F1)",
        SHOTS / "f2_search_1280.png",
        "(b) Pencarian pasien terdaftar (F2)",
        SHOTS / "sk4_fig410_s1_patient_f1_f2.png",
        panel_w=820,
        max_crop_h=1150,
    )

    compose_side_by_side(
        SHOTS / "f3_upload_1280.png",
        "(a) Unggah foto dan konfirmasi jarak (F3)",
        SHOTS / "f3_draft_1280.png",
        "(b) Draf segmentasi dan overlay batas luka (F3–F4)",
        SHOTS / "sk4_fig411_s2_upload_draft.png",
        panel_w=820,
        max_crop_h=1320,
    )

    crop_invalid(SHOTS / "f11_invalid_1280.png", SHOTS / "f11_invalid_1280_crop.png", max_h=820)


if __name__ == "__main__":
    main()
