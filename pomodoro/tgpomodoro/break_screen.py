"""Layar Touch Grass: layar penuh saat istirahat, mengajak pengguna benar-benar rehat.

Selalu bisa ditutup dengan tombol "Lewati" atau Esc (timer istirahat tetap berjalan).
Matikan lewat config: {"timer": {"break_screen": false}}.
"""

from __future__ import annotations

import random

import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
from gi.repository import Gdk, GLib, Gtk  # noqa: E402

from .grass import GrassWidget  # noqa: E402
from .grass_model import progress, stage_text  # noqa: E402
from .view_model import format_time  # noqa: E402

TIPS = (
    "Berdiri dan regangkan badan sebentar.",
    "Minum air putih dulu.",
    "Lihat benda yang jauh selama 20 detik biar mata rileks.",
    "Jalan sebentar keluar ruangan, hirup udara segar.",
    "Tarik napas dalam-dalam 5 kali.",
    "Jauhkan HP. Istirahat itu juga bagian dari belajar.",
)


class BreakScreen(Gtk.Window):
    def __init__(self, remaining_fn, sessions: int, goal: int, long_break: bool):
        super().__init__(title="Waktunya touch grass")
        self._remaining_fn = remaining_fn
        self.get_style_context().add_class("tg-break")
        self.set_decorated(False)
        self.set_keep_above(True)
        self.set_skip_taskbar_hint(True)
        self.connect("key-press-event", self._on_key)

        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14,
                      halign=Gtk.Align.CENTER, valign=Gtk.Align.CENTER)

        badge = Gtk.Label(label="ISTIRAHAT PANJANG" if long_break else "ISTIRAHAT", halign=Gtk.Align.CENTER)
        badge.get_style_context().add_class("tg-break-badge")
        title = Gtk.Label(label="Waktunya touch grass beneran" if long_break else "Waktunya touch grass")
        title.get_style_context().add_class("tg-break-title")
        tip = Gtk.Label(label=random.choice(TIPS))
        tip.get_style_context().add_class("tg-break-tip")
        self._time = Gtk.Label()
        self._time.get_style_context().add_class("tg-break-time")

        self._grass = GrassWidget(height=150, blade_width=12)
        self._grass.set_size_request(560, 150)
        story = Gtk.Label(label=stage_text(sessions, goal))
        story.get_style_context().add_class("tg-break-tip")

        skip = Gtk.Button(label="Lewati (Esc)", halign=Gtk.Align.CENTER)
        skip.connect("clicked", lambda _b: self.close())

        for w in (badge, title, tip, self._time, self._grass, story, skip):
            box.pack_start(w, False, False, 0)
        self.add(box)

        self._update()
        self._timer = GLib.timeout_add(500, self._update)
        self.connect("destroy", self._on_destroy)
        # Rumput mulai dari sebelum sesi barusan, lalu tumbuh: momen "+1 sesi".
        self._grass.set_progress(progress(max(sessions - 1, 0), goal), animate=False)
        GLib.timeout_add(700, lambda: self._grass.set_progress(progress(sessions, goal)) or False)

    def show_fullscreen(self):
        self.show_all()
        self.fullscreen()
        self.present()

    def _update(self):
        try:
            self._time.set_text(format_time(int(self._remaining_fn())))
        except Exception:  # tampilan saja: jangan sampai mengganggu timer
            pass
        return True

    def _on_key(self, _w, event):
        if event.keyval == Gdk.KEY_Escape:
            self.close()
            return True
        return False

    def _on_destroy(self, *_args):
        if self._timer:
            GLib.source_remove(self._timer)
            self._timer = None
