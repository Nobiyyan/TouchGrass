#!/usr/bin/env python3
"""Buat ulang gambar layar booting: logo dari wallpaper + bingkai animasi rumput.

Hanya perlu dijalankan kalau wallpaper atau bentuk rumputnya berubah; hasilnya ikut di-commit.
    sudo apt install python3-pil python3-numpy python3-cairo
    python3 iso/plymouth/make_assets.py
"""

import sys
from pathlib import Path

import cairo
import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
OUT = HERE / "touchgrass"
sys.path.insert(0, str(REPO / "pomodoro"))
from tgpomodoro.grass_model import blades  # noqa: E402

LOGO_BOX = (636, 322, 1038, 580)  # posisi logo + tulisan di wallpaper
TEXT_TOP = 506 - LOGO_BOX[1]      # di atas baris ini emblem lime, di bawahnya tulisan putih
FRAMES, GRASS_W, GRASS_H, BLADE_W = 24, 320, 60, 7.0
SHADES = ((0x1B, 0x5E, 0x3A), (0x2E, 0x8B, 0x57), (0x8B, 0xD4, 0x50))  # sama dengan pomodoro/grass.py


def make_logo():
    """Pisahkan logo dari latar: seberapa jauh warna piksel bergeser dari latar ke warna logo = alpha."""
    crop = np.asarray(Image.open(REPO / "iso/assets/touchgrass-wallpaper.png").convert("RGB").crop(LOGO_BOX), float)
    back = np.median(crop[:, :8].reshape(-1, 3), axis=0)
    out = np.zeros((*crop.shape[:2], 4), np.uint8)
    for rows, color in ((slice(0, TEXT_TOP), None), (slice(TEXT_TOP, None), (255, 255, 255))):
        part = crop[rows]
        if color is None:
            color = np.median(part[part[..., 1] > 200], axis=0)
        axis = np.asarray(color, float) - back
        alpha = ((part - back) @ axis) / (axis @ axis)
        alpha = np.clip((alpha - 0.06) / 0.90, 0, 1)  # buang tekstur halus latar
        out[rows][..., :3] = np.round(color)
        out[rows][..., 3] = np.round(alpha * 255)
    Image.fromarray(out, "RGBA").save(OUT / "logo.png", optimize=True)
    print("latar", [round(c / 255, 3) for c in back], "logo", out.shape[1], "x", out.shape[0])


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
        surface.write_to_png(str(OUT / f"grass-{i}.png"))


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    make_logo()
    make_grass()
