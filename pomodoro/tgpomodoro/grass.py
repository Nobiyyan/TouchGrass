"""Gambar rumput yang tumbuh (GTK 3 + cairo). Logika tinggi helai ada di grass_model.py."""

from __future__ import annotations

import gi

gi.require_version("Gtk", "3.0")
from gi.repository import GLib, Gtk  # noqa: E402

from .grass_model import blades  # noqa: E402

# Palet TouchGrass: gelap -> terang (lime), tanah sedikit lebih gelap dari latar.
SHADES = ((0x1B, 0x5E, 0x3A), (0x2E, 0x8B, 0x57), (0x8B, 0xD4, 0x50))
SOIL = (0x0A, 0x22, 0x18)
ANIM_STEPS = 24
ANIM_MS = 30


def _rgb(c):
    return c[0] / 255, c[1] / 255, c[2] / 255


class GrassWidget(Gtk.DrawingArea):
    """Area rumput. set_progress(p) menumbuhkan rumput dengan animasi singkat."""

    def __init__(self, height: int = 80, blade_width: float = 7.0):
        super().__init__()
        self.set_size_request(-1, height)
        self._blade_width = blade_width
        self._shown = 0.0
        self._target = 0.0
        self._anim = None
        self.connect("draw", self._on_draw)

    def set_progress(self, p: float, animate: bool = True) -> None:
        self._target = max(0.0, min(1.0, p))
        if not animate:
            self._shown = self._target
            self.queue_draw()
            return
        if self._anim is None:
            self._anim = GLib.timeout_add(ANIM_MS, self._step)

    def _step(self):
        diff = self._target - self._shown
        if abs(diff) < 0.005:
            self._shown = self._target
            self._anim = None
            self.queue_draw()
            return False
        self._shown += diff / ANIM_STEPS * 4
        self.queue_draw()
        return True

    def _on_draw(self, _widget, cr):
        if cr is None:  # cairo untuk Python tidak tersedia: lewati gambar
            return False
        w = self.get_allocated_width()
        h = self.get_allocated_height()
        soil_h = max(6.0, h * 0.08)
        ground = h - soil_h
        bw = self._blade_width
        side = bw * 2.2  # jarak tepi = condong terjauh, supaya ujung helai tidak terpotong

        for shade in range(3):  # gelap di belakang, lime di depan
            cr.set_source_rgb(*_rgb(SHADES[shade]))
            for b in blades(self._shown):
                if b.shade != shade:
                    continue
                x = side + b.x * (w - 2 * side)
                tip_x = x + b.lean * bw * 2.2
                tip_y = ground - b.height * (ground - 2)
                cr.move_to(x - bw / 2, ground)
                cr.curve_to(x - bw / 2, ground - (ground - tip_y) * 0.5,
                            tip_x - bw * 0.15, tip_y + (ground - tip_y) * 0.25, tip_x, tip_y)
                cr.curve_to(tip_x + bw * 0.15, tip_y + (ground - tip_y) * 0.25,
                            x + bw / 2, ground - (ground - tip_y) * 0.5, x + bw / 2, ground)
                cr.close_path()
            cr.fill()

        cr.set_source_rgb(*_rgb(SOIL))
        cr.rectangle(0, ground, w, soil_h)
        cr.fill()
        return False
