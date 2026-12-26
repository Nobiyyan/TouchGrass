"""Jendela Zen Mode (GTK 3). Aturan mulai, berhenti, dan waktu habis ada di ExamEngine."""
import time

import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
from gi.repository import Gdk, GLib, Gtk

from . import config
from .engine import GIVE_UP_PHRASE, GIVE_UP_WAIT_SEC, gives_up
from .storage import ExamError

# Palet TouchGrass (sama dengan wallpaper dan Pomodoro): hijau hutan gelap + aksen lime.
CSS = b"""
@define-color tg_bg      #0F2E22;
@define-color tg_card    #163D2C;
@define-color tg_line    #2A5A43;
@define-color tg_accent  #8BD450;
@define-color tg_danger  #E0705A;
@define-color tg_text    #FFFFFF;
@define-color tg_muted   #C9D8CF;

window { background-color: @tg_bg; color: @tg_text; }
label { color: @tg_text; }
.tg-title { font-size: 24px; font-weight: 800; color: @tg_accent; }
.tg-dim   { font-size: 13px; color: @tg_muted; }
.tg-time  { font-size: 56px; font-weight: 800; font-feature-settings: "tnum"; }
.tg-card  { background-color: @tg_card; border: 1px solid @tg_line; border-radius: 12px; padding: 12px 14px; }

entry, spinbutton { background-color: @tg_card; background-image: none; color: @tg_text; caret-color: @tg_accent;
        border: 1px solid @tg_line; border-radius: 10px; box-shadow: none; min-height: 34px; }
entry { padding: 0 10px; }
entry:focus, spinbutton:focus { border-color: @tg_accent; }
entry:disabled { opacity: 0.45; }
entry selection, spinbutton selection { background-color: @tg_accent; color: @tg_bg; }
spinbutton entry { background: none; border: none; min-height: 32px; }
spinbutton button { background: none; border: none; border-radius: 0; padding: 0 8px; }

button { background-image: none; background-color: @tg_card; color: @tg_text;
         border: 1px solid @tg_line; border-radius: 10px; padding: 9px 14px;
         box-shadow: none; text-shadow: none; }
button:hover { background-color: shade(@tg_card, 1.25); }
button:disabled { opacity: 0.45; }
button.suggested-action { background-color: @tg_accent; border-color: @tg_accent; font-weight: bold; }
button.suggested-action label { color: @tg_bg; }
button.suggested-action:hover { background-color: shade(@tg_accent, 1.08); }
button.destructive-action { background-color: transparent; border-color: @tg_danger; }
button.destructive-action label { color: @tg_danger; }
button.destructive-action:hover { background-color: alpha(@tg_danger, 0.15); }
"""

APP_ID = "org.touchgrass.ZenMode"
REOPEN_FIREFOX = "Buka ulang Firefox supaya semua situs bisa dibuka lagi."


def _load_css():
    provider = Gtk.CssProvider()
    try:
        provider.load_from_data(CSS)
    except GLib.Error:
        return  # tema gagal dimuat: tetap jalan dengan tampilan bawaan
    Gtk.StyleContext.add_provider_for_screen(
        Gdk.Screen.get_default(), provider, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION
    )


def _style(widget, *names):
    for name in names:
        widget.get_style_context().add_class(name)
    return widget


def _label(*names, text="", **props):
    return _style(Gtk.Label(label=text, **{"xalign": 0, "wrap": True, **props}), *names)


def _button(text, on_click, *names):
    button = _style(Gtk.Button(label=text), *names)
    button.connect("clicked", on_click)
    return button


class ZenWindow(Gtk.Window):
    def __init__(self, engine):
        super().__init__(title="Zen Mode", icon_name="security-high")
        self.engine = engine
        self._running = False
        self._default_min = None  # durasi dari Pengaturan yang terakhir dipasang ke kolom Lama
        self._unlock_at = None  # kapan kalimat boleh diketik; None = tidak sedang mau berhenti

        self.message = _label()
        self.minutes = Gtk.SpinButton.new_with_range(1, config.MAX_DURATION_MIN, 5)
        self.minutes.set_numeric(True)
        self.duration = Gtk.Box(spacing=10)
        self.duration.pack_start(_label(text="Lama"), False, False, 0)
        self.duration.pack_start(self.minutes, False, False, 0)
        self.duration.pack_start(_label("tg-dim", text="menit"), False, False, 0)
        self.countdown = _label("tg-time", xalign=0.5, wrap=False)
        self.details = _label("tg-card", yalign=0)
        self.note = _label("tg-dim")
        self.start_button = _button("Mulai", self._on_start, "suggested-action")
        self.stop_button = _button("Berhenti", self._on_stop)

        self.wait = _label()
        self.phrase = Gtk.Entry()
        self.phrase.connect("changed", lambda _e: self.give_up_button.set_sensitive(gives_up(self.phrase.get_text())))
        self.phrase.connect("activate", self._on_give_up)
        self.give_up_button = _button("Berhenti", self._on_give_up, "destructive-action")
        buttons = Gtk.Box(spacing=10, homogeneous=True)
        buttons.pack_start(self.give_up_button, True, True, 0)
        buttons.pack_start(_button("Lanjut Zen Mode", self._on_continue, "suggested-action"), True, True, 0)
        self.give_up = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        for widget in (self.wait, self.phrase, buttons):
            self.give_up.pack_start(widget, False, False, 0)

        self.feedback = _label()
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        for widget in (_label("tg-title", text="Zen Mode"), self.message, self.duration, self.countdown,
                       self.details, self.note, self.start_button, self.stop_button, self.give_up, self.feedback):
            box.pack_start(widget, widget is self.details, True, 0)
        box.show_all()
        self.add(box)
        self.set_default_size(480, 480)
        self.set_position(Gtk.WindowPosition.CENTER)  # jangan menutupi ikon di desktop
        self.set_border_width(20)
        self.refresh()
        GLib.timeout_add_seconds(1, self.refresh)

    # ---------- tampilan ----------
    def refresh(self):
        try:
            self.engine.refresh()  # catat waktu habis ke file
            state = self.engine.status()
            active = state["active"]
            cfg = None if active else config.load(self.engine.config_path)
        except ExamError as exc:
            self._show(self.message)
            self.message.set_text(f"Zen Mode tidak bisa dibuka: {exc}")
            return True

        if self._running and not active and state["end_reason"] == "expired":
            self.feedback.set_text(f"Waktunya habis. {REOPEN_FIREFOX}")
        self._running = active
        if not active:
            self._unlock_at = None
            if cfg.duration_min != self._default_min:
                self._default_min = cfg.duration_min
                self.minutes.set_value(cfg.duration_min)
        apps, sites = ((state["allow_apps"], state["allow_sites"]) if active else (cfg.allow_apps, cfg.allow_sites))
        self.details.set_text(f"Aplikasi: {', '.join(apps) or '(tidak ada)'}\n\nSitus: {', '.join(sites) or '(tidak ada)'}")

        if self._unlock_at is not None:
            self._show(self.message, self.countdown, self.give_up)
            self.message.set_text("Berhenti sebelum waktunya?")
            self._refresh_wait()
        elif active:
            self._show(self.message, self.countdown, self.details, self.note, self.stop_button)
            self.message.set_text("Sedang berjalan. Hanya aplikasi dan situs ini yang bisa dibuka.")
            self.note.set_text("Jendela ini boleh ditutup, waktunya tetap berjalan.")
        else:
            self._show(self.message, self.duration, self.details, self.note, self.start_button)
            self.message.set_text("Selama Zen Mode, hanya aplikasi dan situs ini yang bisa dibuka.")
            self.note.set_text("Aplikasi lain ditutup saat mulai, jadi simpan dulu pekerjaanmu.\n"
                               "Daftarnya bisa diubah di Pengaturan TouchGrass.")
        minutes, seconds = divmod(state["remaining_sec"], 60)
        self.countdown.set_text(f"{minutes // 60:02d}:{minutes % 60:02d}:{seconds:02d}")
        return True

    def _show(self, *visible):
        for widget in (self.message, self.duration, self.countdown, self.details, self.note,
                       self.start_button, self.stop_button, self.give_up):
            widget.set_visible(widget in visible)

    def _refresh_wait(self):
        left = round(self._unlock_at - time.monotonic())
        ready = left <= 0
        self.wait.set_text(f"Masih mau berhenti? Ketik: {GIVE_UP_PHRASE}" if ready
                           else f"Tunggu {left} detik dulu, siapa tahu cuma kepikiran sebentar.")
        if ready and not self.phrase.get_sensitive():
            self.phrase.set_sensitive(True)
            self.phrase.grab_focus()

    # ---------- tombol ----------
    def _on_start(self, _button):
        self.minutes.update()  # angka yang baru diketik belum dibaca GTK sebelum ini
        self.feedback.set_text("")
        try:
            self.engine.start(self.minutes.get_value_as_int())
        except ExamError as exc:
            self.feedback.set_text(str(exc))
        self.refresh()

    def _on_stop(self, _button):
        self._unlock_at = time.monotonic() + GIVE_UP_WAIT_SEC
        self.phrase.set_text("")
        self.phrase.set_sensitive(False)
        self.give_up_button.set_sensitive(False)
        self.feedback.set_text("")
        self.refresh()

    def _on_continue(self, _button):
        self._unlock_at = None
        self.feedback.set_text("")
        self.refresh()

    def _on_give_up(self, _widget):
        try:
            self.engine.stop(self.phrase.get_text())
            self.feedback.set_text(f"Zen Mode dihentikan. {REOPEN_FIREFOX}")
        except ExamError as exc:
            self.feedback.set_text(str(exc))
        self.refresh()


class ZenApp(Gtk.Application):
    def __init__(self, engine):
        super().__init__(application_id=APP_ID)  # buka kedua kali hanya memunculkan jendela yang pertama
        self.engine = engine
        self._win = None

    def do_activate(self):
        if self._win is None:
            _load_css()
            self._win = ZenWindow(self.engine)
            self.add_window(self._win)
        self._win.present()


def run(engine) -> int:
    initialized, _ = Gtk.init_check()
    if not initialized:
        raise ExamError("Sesi desktop GTK tidak tersedia. Gunakan CLI untuk pengembangan.")
    return ZenApp(engine).run(None)
