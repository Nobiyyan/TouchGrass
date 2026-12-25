#!/usr/bin/env python3
"""Buat ulang gambar layar booting (Plymouth) dan menu GRUB dari wallpaper.

Hanya perlu dijalankan kalau wallpaper, bentuk rumput, atau fontnya berubah; hasilnya ikut di-commit.
    sudo apt install python3-pil python3-numpy python3-cairo fonts-dejavu-core
    python3 iso/make_assets.py [folder font DejaVu]
"""

import struct
import sys
from pathlib import Path

import cairo
import numpy as np
from PIL import Image, ImageDraw, ImageFont

ISO_DIR = Path(__file__).resolve().parent
REPO = ISO_DIR.parent
SPLASH = ISO_DIR / "plymouth" / "touchgrass"
GRUB = ISO_DIR / "grub" / "touchgrass"
FONT_DIR = Path(sys.argv[1] if len(sys.argv) > 1 else "/usr/share/fonts/truetype/dejavu")
sys.path.insert(0, str(REPO / "pomodoro"))
from tgpomodoro.grass_model import blades  # noqa: E402

WALLPAPER = Image.open(ISO_DIR / "assets/touchgrass-wallpaper.png").convert("RGB")
LOGO_BOX = (636, 322, 1038, 580)  # posisi logo + tulisan di wallpaper
TEXT_TOP = 506 - LOGO_BOX[1]      # di atas baris ini emblem lime, di bawahnya tulisan putih
LEAF_BOX = (1190, 490, 1672, 941)  # daun di pojok kanan bawah wallpaper
WINDOW = (640, 384)  # jendela teks GRUB di tengah layar, lihat iso/grub/touchgrass/theme.txt
FRAMES, GRASS_W, GRASS_H, BLADE_W = 24, 320, 60, 7.0
SHADES = ((0x1B, 0x5E, 0x3A), (0x2E, 0x8B, 0x57), (0x8B, 0xD4, 0x50))  # sama dengan pomodoro/grass.py
ACCENT, CARD, LINE = (0x8B, 0xD4, 0x50), (0x0B, 0x3D, 0x2E), (0x2A, 0x5A, 0x43)


def back_color(pixels):
    return np.median(pixels.reshape(-1, 3), axis=0)


def coverage(pixels, back, color):
    """0..1: seberapa jauh warna piksel bergeser dari latar ke warna gambar. Tekstur halus latar dibuang."""
    axis = np.asarray(color, float) - back
    return np.clip((((pixels - back) @ axis) / (axis @ axis) - 0.06) / 0.90, 0, 1)


# ---------- layar booting ----------
def save_shared(image, name: str):
    """Dipakai menu GRUB dan layar booting di posisi yang sama, jadi gambarnya tidak melompat."""
    for folder in (SPLASH, GRUB):
        image.save(folder / name, optimize=True)


def make_logo():
    crop = np.asarray(WALLPAPER.crop(LOGO_BOX), float)
    back = back_color(crop[:, :8])
    out = np.zeros((*crop.shape[:2], 4), np.uint8)
    for rows, color in ((slice(0, TEXT_TOP), None), (slice(TEXT_TOP, None), (255, 255, 255))):
        part = crop[rows]
        if color is None:
            color = np.median(part[part[..., 1] > 200], axis=0)
        out[rows][..., :3] = np.round(color)
        out[rows][..., 3] = np.round(coverage(part, back, color) * 255)
    logo = Image.fromarray(out, "RGBA")
    save_shared(logo, "logo.png")
    print("latar", [round(c / 255, 3) for c in back.tolist()], "logo", logo.size)
    return logo, tuple(round(c) for c in back.tolist())


def make_leaf(back):
    part = np.asarray(WALLPAPER.crop(LEAF_BOX), float)
    color = np.median(part[part[..., 1] > 85], axis=0)
    out = np.zeros((*part.shape[:2], 4), np.uint8)
    out[..., :3] = np.round(color)
    out[..., 3] = np.round(coverage(part, np.asarray(back, float), color) * 255)
    save_shared(Image.fromarray(out, "RGBA"), "leaf.png")


def make_grass():
    for i in range(FRAMES):
        surface = cairo.ImageSurface(cairo.FORMAT_ARGB32, GRASS_W, GRASS_H)
        cr = cairo.Context(surface)
        ground, side = GRASS_H - 5, BLADE_W * 2.2
        for shade, rgb in enumerate(SHADES):
            cr.set_source_rgb(*(c / 255 for c in rgb))
            for b in blades(i / (FRAMES - 1)):
                if b.shade != shade:
                    continue
                x = side + b.x * (GRASS_W - 2 * side)
                tip_x, rise = x + b.lean * BLADE_W * 2.2, b.height * (ground - 2)
                cr.move_to(x - BLADE_W / 2, ground)
                cr.curve_to(x - BLADE_W / 2, ground - rise * 0.5,
                            tip_x - BLADE_W * 0.15, ground - rise * 0.75, tip_x, ground - rise)
                cr.curve_to(tip_x + BLADE_W * 0.15, ground - rise * 0.75,
                            x + BLADE_W / 2, ground - rise * 0.5, x + BLADE_W / 2, ground)
                cr.close_path()
            cr.fill()
        cr.set_source_rgb(*(c / 255 for c in SHADES[1]))
        cr.rectangle(0, ground, GRASS_W, 2)
        cr.fill()
        surface.write_to_png(str(SPLASH / f"grass-{i}.png"))


# ---------- menu GRUB ----------
def make_window(logo, back):
    """Isi jendela teks GRUB selama kernel dimuat: logo di posisi yang sama dengan menunya."""
    loading = Image.new("RGB", WINDOW, back)
    loading.paste(logo, (WINDOW[0] // 2 - logo.width // 2, WINDOW[1] // 2 - 175), logo)
    loading.save(GRUB / "loading.png", optimize=True)
    Image.new("RGB", (4, 1000), back).save(GRUB / "window_s.png")  # penutup menu di bawah jendela


def make_boxes():
    """Kotak bersudut bulat untuk tiap pilihan, dipotong 9 bagian seperti yang diminta GRUB."""
    edge, big = 9, 8
    for name, fill, line in (("select", ACCENT, ACCENT), ("item", CARD, LINE)):
        size = (edge * 2 + 4) * big
        image = Image.new("RGBA", (size, size), (*line, 0))
        ImageDraw.Draw(image).rounded_rectangle((0, 0, size - 1, size - 1), edge * big, (*fill, 255), (*line, 255), big)
        image = image.resize((size // big,) * 2, Image.LANCZOS)
        a, b, c = (0, edge), (edge, edge + 4), (edge + 4, edge * 2 + 4)
        for part, (x, y) in {"nw": (a, a), "n": (b, a), "ne": (c, a), "w": (a, b), "c": (b, b), "e": (c, b),
                             "sw": (a, c), "s": (b, c), "se": (c, c)}.items():
            image.crop((x[0], y[0], x[1], y[1])).save(GRUB / f"{name}_{part}.png")
    for name, color in (("scroll", ACCENT), ("track", LINE)):  # garis gulir, hanya muncul di layar kecil
        Image.new("RGB", (4, 4), color).save(GRUB / f"{name}_c.png")


def make_font(source: str, name: str, weight: str, size: int, target: str):
    """Font GRUB (PFF2): bitmap 1 bit per piksel, hanya huruf ASCII. Huruf lain memakai unicode.pf2 dari ISO."""
    font = ImageFont.truetype(str(FONT_DIR / source), size, layout_engine=ImageFont.Layout.BASIC)
    glyphs, widths, heights = [], [1], [1]
    for code in range(0x20, 0x7F):
        mask, (x, y) = font.getmask2(chr(code), "1", anchor="ls")
        width, height = mask.size
        bits = "".join("1" if mask.getpixel((i, j)) else "0" for j in range(height) for i in range(width))
        packed = int(bits.ljust(-(-len(bits) // 8) * 8, "0") or "0", 2).to_bytes(-(-len(bits) // 8), "big")
        advance = round(font.getlength(chr(code), "1"))
        glyphs.append((code, struct.pack(">HHhhh", width, height, x, -(y + height), advance) + packed))
        widths.append(width)
        heights.append(height)
    ascent, descent = font.getmetrics()

    def section(tag, data):
        return tag + struct.pack(">I", len(data)) + data

    head = section(b"FILE", b"PFF2") + b"".join(section(tag, text.encode() + b"\0") for tag, text in (
        (b"NAME", f"{name} {size}"), (b"FAMI", name.split()[0]), (b"WEIG", weight), (b"SLAN", "normal")))
    head += b"".join(section(tag, struct.pack(">H", value)) for tag, value in (
        (b"PTSZ", size), (b"MAXW", max(widths)), (b"MAXH", max(heights)), (b"ASCE", ascent), (b"DESC", descent)))
    offset = len(head) + 8 + 9 * len(glyphs) + 8
    index = b""
    for code, data in glyphs:
        index += struct.pack(">IBI", code, 0, offset)
        offset += len(data)
    body = b"DATA" + b"\xff" * 4 + b"".join(data for _code, data in glyphs)
    (GRUB / target).write_bytes(head + section(b"CHIX", index) + body)


if __name__ == "__main__":
    SPLASH.mkdir(parents=True, exist_ok=True)
    GRUB.mkdir(parents=True, exist_ok=True)
    logo, back = make_logo()
    make_leaf(back)
    make_grass()
    make_window(logo, back)
    make_boxes()
    make_font("DejaVuSans-Bold.ttf", "TouchGrass Bold", "bold", 18, "item.pf2")
    make_font("DejaVuSans.ttf", "TouchGrass Regular", "normal", 14, "hint.pf2")
