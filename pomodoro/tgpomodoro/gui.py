"""Tampilan Pomodoro (GTK 3): kotak timer kecil di pojok kanan atas layar.

Jalankan:  python3 run_gui.py   (atau: python3 -m tgpomodoro.gui)
"""

from __future__ import annotations

import logging
import sys

import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
from gi.repository import Gdk, GLib, Gtk  # noqa: E402

from . import notify  # noqa: E402
from .break_screen import BreakScreen  # noqa: E402
from .config import load_break_screen_enabled, load_timer_config  # noqa: E402
from .engine import FOCUS, NOTIFICATION_TEXT, Engine  # noqa: E402
from .grass import GrassWidget  # noqa: E402
from .grass_model import progress, stage_text  # noqa: E402
from .state_file import StateWriter  # noqa: E402
from .stats import StudyStats, Summary  # noqa: E402
from .view_model import build_view  # noqa: E402

log = logging.getLogger(__name__)

APP_ID = "org.touchgrass.Pomodoro"

# Palet TouchGrass (sama dengan wallpaper): hijau hutan gelap + aksen lime.
CSS = b"""
@define-color tg_bg      #0F2E22;
@define-color tg_card    #163D2C;
@define-color tg_line    #2A5A43;
@define-color tg_accent  #8BD450;
@define-color tg_text    #FFFFFF;
@define-color tg_muted   #C9D8CF;

window, .tg-root { background-color: @tg_bg; color: @tg_text; }
.tg-root { padding: 16px 18px; border: 1px solid @tg_line; border-radius: 14px; }
label { color: @tg_text; }
.tg-time { font-size: 44px; font-weight: 800; font-feature-settings: "tnum"; margin: 8px 0 14px 0;
           color: @tg_text; }
.tg-dim  { font-size: 12px; color: @tg_muted; }
.tg-val  { font-weight: bold; color: @tg_accent; }

button { background-image: none; background-color: @tg_card; color: @tg_text;
         border: 1px solid @tg_line; border-radius: 10px; padding: 7px 12px;
         box-shadow: none; text-shadow: none; }
button:hover { background-color: shade(@tg_card, 1.25); }
button:active { background-color: shade(@tg_card, 0.85); }
button.suggested-action { background-color: @tg_accent; border-color: @tg_accent; font-weight: bold; }
button.suggested-action label { color: @tg_bg; }
button.suggested-action:hover { background-color: shade(@tg_accent, 1.08); }

.tg-link { padding: 0; margin-top: 12px; font-size: 12px;
           border: none; background: none; box-shadow: none; }
.tg-link label { color: @tg_accent; }
.tg-link:hover label { text-decoration-line: underline; }

/* Layar Touch Grass (istirahat) */
.tg-break { background-color: @tg_bg; }
.tg-break-badge { font-size: 13px; font-weight: bold; color: @tg_bg; background-color: @tg_accent;
                  border-radius: 999px; padding: 4px 14px; }
.tg-break-title { font-size: 48px; font-weight: 800; color: @tg_text; }
.tg-break-tip   { font-size: 17px; color: @tg_muted; }
.tg-break-time  { font-size: 84px; font-weight: 800; color: @tg_accent; font-feature-settings: "tnum"; }
"""


class TimerWindow(Gtk.ApplicationWindow):
    WIDTH = 240
    MARGIN = 12

    def __init__(self, app, engine: Engine | None = None, stats: StudyStats | None = None):
        super().__init__(application=app, title="TouchGrass Timer")
        self._writer = StateWriter()
        self.engine = engine or Engine(state_writer=self._writer)
        self.stats = stats or StudyStats()
        self._cfg = load_timer_config()
        self._manual_start = False
        self._ticks = 0
        self._break_screen = None

        self.set_decorated(False)
        self.set_resizable(False)
        self.set_keep_above(True)
        self.set_default_size(self.WIDTH, -1)
        self.add_events(Gdk.EventMask.BUTTON_PRESS_MASK)
        self.connect("button-press-event", self._on_press)
        self.connect("delete-event", self._on_delete)

        self._build()
        self.engine.subscribe(self._on_event)
        self._writer.write(self.engine.snapshot)  # bersihkan status basi dari sesi sebelumnya
        self._refresh(self.engine.snapshot)
        GLib.timeout_add(200, self._on_tick)

    # ---------- susunan tampilan ----------
    def _build(self):
        self._stack = Gtk.Stack(vhomogeneous=False)  # kotak timer tidak ikut setinggi halaman catatan
        self._stack.add_named(self._build_timer_page(), "timer")
        self._stack.add_named(self._build_stats_page(), "stats")
        root = Gtk.Box()
        root.get_style_context().add_class("tg-root")
        root.pack_start(self._stack, True, True, 0)
        self.add(root)

    def _build_timer_page(self):
        page = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)

        top = Gtk.Box(spacing=8)
        self._title = Gtk.Label(xalign=0, use_markup=True)
        self._round = Gtk.Label(xalign=1)
        self._round.get_style_context().add_class("tg-dim")
        top.pack_start(self._title, True, True, 0)
        top.pack_end(self._round, False, False, 0)

        self._time = Gtk.Label(label="25:00")
        self._time.get_style_context().add_class("tg-time")

        buttons = Gtk.Box(spacing=8, homogeneous=True)
        self._main = Gtk.Button()
        self._main.connect("clicked", self._on_main)
        self._stop = Gtk.Button(label="Berhenti")
        self._stop.set_no_show_all(True)
        self._stop.connect("clicked", self._on_stop)
        buttons.pack_start(self._main, True, True, 0)
        buttons.pack_start(self._stop, True, True, 0)

        link = Gtk.Button(label="Catatan belajar", relief=Gtk.ReliefStyle.NONE, halign=Gtk.Align.START)
        link.get_style_context().add_class("tg-link")
        link.connect("clicked", lambda _b: self._show_stats())

        for w in (top, self._time, buttons, link):
            page.pack_start(w, False, False, 0)
        return page

    def _build_stats_page(self):
        page = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        page.pack_start(Gtk.Label(label="<b>Catatan belajar</b>", xalign=0, use_markup=True), False, False, 0)

        self._stats_grass = GrassWidget(height=70)  # rumput tumbuh tiap sesi fokus selesai
        self._stats_story = Gtk.Label(xalign=0, wrap=True, max_width_chars=30)
        self._stats_story.get_style_context().add_class("tg-dim")
        page.pack_start(self._stats_grass, False, False, 0)
        page.pack_start(self._stats_story, False, False, 0)

        grid = Gtk.Grid(row_spacing=8, column_spacing=12)
        self._stat_vals = []
        for i, text in enumerate(("Sesi selesai hari ini", "Menit fokus hari ini", "Menit fokus minggu ini")):
            grid.attach(Gtk.Label(label=text, xalign=0, hexpand=True), 0, i, 1, 1)
            val = Gtk.Label(label="0", xalign=1)
            val.get_style_context().add_class("tg-val")
            grid.attach(val, 1, i, 1, 1)
            self._stat_vals.append(val)
        page.pack_start(grid, False, False, 0)

        back = Gtk.Button(label="Kembali")
        back.connect("clicked", lambda _b: self._stack.set_visible_child_name("timer"))
        page.pack_start(back, False, False, 0)
        return page

    # ---------- posisi ----------
    def place_top_right(self):
        display = Gdk.Display.get_default()
        monitor = display.get_primary_monitor() or display.get_monitor(0)
        if monitor is None:
            return
        area = monitor.get_workarea()  # di luar panel XFCE
        width = max(self.WIDTH, self.get_preferred_width()[1])
        self.move(area.x + area.width - width - self.MARGIN, area.y + self.MARGIN)

    def _on_press(self, _w, event):
        if event.button == 1:  # geser kotak dengan menyeret bagian yang kosong
            self.begin_move_drag(1, int(event.x_root), int(event.y_root), event.time)
        return False

    # ---------- aksi tombol ----------
    def _on_main(self, _btn):
        state = self.engine.snapshot.state
        if state == "idle":
            self._manual_start = True  # ditekan pengguna, tidak perlu bunyi/notifikasi
            try:
                self.engine.start()
            finally:
                self._manual_start = False
        elif state == "paused":
            self.engine.resume()
        else:
            self.engine.pause()
        self._refresh(self.engine.snapshot)

    def _on_stop(self, _btn):
        if self._confirm_stop():
            self.engine.stop()
            self._refresh(self.engine.snapshot)

    def _confirm_stop(self) -> bool:
        """Tanya 'Yakin berhenti?' hanya untuk sesi fokus (termasuk saat fokus dijeda)."""
        if self.engine.snapshot.phase != FOCUS:
            return True
        dlg = Gtk.MessageDialog(
            transient_for=self, modal=True, message_type=Gtk.MessageType.QUESTION, text="Yakin berhenti?"
        )
        dlg.format_secondary_text("Sesi fokus yang dihentikan tidak dihitung selesai.")
        dlg.add_button("Batal", Gtk.ResponseType.CANCEL)
        dlg.add_button("Ya, berhenti", Gtk.ResponseType.OK)
        dlg.set_default_response(Gtk.ResponseType.CANCEL)
        dlg.set_keep_above(True)
        response = dlg.run()
        dlg.destroy()
        return response == Gtk.ResponseType.OK

    def _on_delete(self, *_args):
        """Menutup jendela (mis. Alt+F4) saat fokus juga bertanya dulu."""
        if not self._confirm_stop():
            return True  # batal, jendela tetap terbuka
        self.engine.stop()  # tulis status idle supaya pemblokir tidak menyangkut
        return False

    def _show_stats(self):
        self._refresh_stats()
        self._stack.set_visible_child_name("stats")

    # ---------- event dan pembaruan ----------
    def _on_event(self, ev):
        if ev.name == "focus_completed" and ev.focus_minutes:
            try:
                self.stats.record_focus_session(ev.focus_minutes)
            except OSError:
                log.exception("Gagal menyimpan Catatan Belajar")
            self._refresh_stats()
        if ev.name.endswith("_started"):
            self._cfg = load_timer_config()
        if ev.name in ("short_break_started", "long_break_started"):
            self._open_break_screen(long_break=ev.name == "long_break_started")
        elif ev.name in ("focus_started", "stopped"):
            self._close_break_screen()
        text = NOTIFICATION_TEXT.get(ev.name)
        if text and not (self._manual_start and ev.name == "focus_started"):
            notify.notify(text)
            if not notify.play_sound():
                Gdk.beep()

    # ---------- Layar Touch Grass ----------
    def _open_break_screen(self, long_break: bool):
        self._close_break_screen()
        if not load_break_screen_enabled():
            return
        try:
            sessions = self.stats.today().sessions
        except OSError:
            sessions = 0
        try:  # fitur tampilan: kalau gagal, timer tetap jalan
            screen = BreakScreen(lambda: self.engine.snapshot.remaining_sec, sessions,
                                 self._cfg.rounds, long_break)
            screen.connect("destroy", self._on_break_screen_destroyed)
            self._break_screen = screen
            screen.show_fullscreen()
        except Exception:
            log.exception("Layar Touch Grass gagal dibuka")
            self._break_screen = None

    def _on_break_screen_destroyed(self, screen):
        if self._break_screen is screen:
            self._break_screen = None

    def _close_break_screen(self):
        screen, self._break_screen = self._break_screen, None
        if screen is not None:
            screen.destroy()

    def _on_tick(self):
        try:
            self._ticks += 1
            snap = self.engine.tick()
            if snap.state == "idle" and self._ticks % 10 == 0:
                self._cfg = load_timer_config()  # durasi baru dari Panel Pengaturan
            self._refresh(snap)
        except Exception:
            log.exception("Gagal memperbarui timer")
        return True  # lanjut berjalan

    def _refresh(self, snap):
        v = build_view(snap, self._cfg)
        title = GLib.markup_escape_text(v.title)
        self._title.set_markup(f'<span foreground="{v.color}">●</span>  <b>{title}</b>')
        self._round.set_text(v.round_text)
        self._time.set_text(v.time_text)
        self._main.set_label(v.main_text)
        ctx = self._main.get_style_context()
        (ctx.add_class if v.main_primary else ctx.remove_class)("suggested-action")
        self._stop.set_visible(v.show_stop)

    def _refresh_stats(self):
        try:
            today, week = self.stats.today(), self.stats.week()
        except OSError:
            today = week = Summary(0, 0)
        for label_, value in zip(self._stat_vals, (today.sessions, today.minutes, week.minutes)):
            label_.set_text(str(value))
        self._stats_grass.set_progress(progress(today.sessions, self._cfg.rounds))
        self._stats_story.set_text(stage_text(today.sessions, self._cfg.rounds))


class App(Gtk.Application):
    def __init__(self):
        super().__init__(application_id=APP_ID)  # satu aplikasi saja: buka kedua kali hanya memunculkan yang pertama
        self._win = None

    def do_startup(self):
        Gtk.Application.do_startup(self)
        provider = Gtk.CssProvider()
        try:
            provider.load_from_data(CSS)
        except GLib.Error:
            log.exception("Tema TouchGrass gagal dimuat, pakai tampilan bawaan")
            return
        Gtk.StyleContext.add_provider_for_screen(
            Gdk.Screen.get_default(), provider, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION
        )

    def do_activate(self):
        if self._win is None:
            self._win = TimerWindow(self)
            self._win.show_all()
            self._win.place_top_right()
        self._win.present()


def main() -> int:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
    return App().run(sys.argv)


if __name__ == "__main__":
    sys.exit(main())
