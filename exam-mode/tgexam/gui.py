"""Jendela kendali Exam Mode GTK3. Logika berasal dari ExamEngine yang sama."""
import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
from gi.repository import Gdk, GLib, Gtk

from . import config
from .storage import ExamError
from .security import valid_hash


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
.title { font-size: 24px; font-weight: 800; color: @tg_accent; }
scrolledwindow, scrolledwindow viewport { background-color: @tg_card; border-radius: 10px; }
scrolledwindow label { color: @tg_muted; padding: 10px 12px; }
entry { background-color: @tg_card; color: @tg_text; border: 1px solid @tg_line;
        border-radius: 8px; padding: 6px 10px; caret-color: @tg_accent; }
entry:focus { border-color: @tg_accent; }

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


def _load_css():
    provider = Gtk.CssProvider()
    try:
        provider.load_from_data(CSS)
    except GLib.Error:
        return  # tema gagal dimuat: tetap jalan dengan tampilan bawaan
    Gtk.StyleContext.add_provider_for_screen(
        Gdk.Screen.get_default(), provider, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION
    )


class ExamWindow(Gtk.Window):
    def __init__(self, engine):
        super().__init__(title="TouchGrass OS — Mode Ujian")
        self.engine = engine
        self.set_default_size(510, 440)
        self.set_border_width(20)
        self.set_resizable(True)
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        self.add(box)
        header = Gtk.Label(label="Mode Ujian")
        header.set_xalign(0)
        header.get_style_context().add_class("title")
        box.pack_start(header, False, False, 0)
        self.status_label = Gtk.Label()
        self.status_label.set_xalign(0)
        self.status_label.set_line_wrap(True)
        box.pack_start(self.status_label, False, False, 0)
        self.countdown = Gtk.Label()
        box.pack_start(self.countdown, False, False, 5)
        self.details = Gtk.Label()
        self.details.set_xalign(0)
        self.details.set_line_wrap(True)
        self.details.set_selectable(True)
        self.details.set_can_focus(False)  # tanpa ini teksnya langsung ter-blok saat jendela dibuka
        scroll = Gtk.ScrolledWindow()
        scroll.set_min_content_height(110)
        scroll.add(self.details)
        box.pack_start(scroll, True, True, 0)

        self.start_button = self._button("Mulai ujian", "start", "Kode pengawas", "suggested-action")
        self.end_button = self._button("Akhiri ujian", "end", "Kode pengawas")
        self.emergency_button = self._button("Kode darurat", "emergency", "Kode darurat", "destructive-action")
        self.reset_button = self._button("Akhiri override darurat", "reset_emergency", "Kode pengawas")
        for button in (self.start_button, self.end_button, self.emergency_button, self.reset_button):
            box.pack_start(button, False, False, 0)

        self.feedback = Gtk.Label()
        self.feedback.set_xalign(0)
        self.feedback.set_line_wrap(True)
        box.pack_start(self.feedback, False, False, 0)
        self.connect("destroy", Gtk.main_quit)
        self.refresh()
        GLib.timeout_add_seconds(1, self.refresh)

    def _button(self, title, action, code_label, style=None):
        button = Gtk.Button(label=title)
        if style:
            button.get_style_context().add_class(style)
        button.connect("clicked", self.on_action, action, code_label)
        return button

    def refresh(self):
        try:
            # Commit waktu habis; state efektif tetap diperhitungkan pembaca
            # walaupun proses ini ditutup.
            self.engine.refresh()
            state = self.engine.status()
            active, override = state["active"], state["emergency_override"]
            try:
                supervisor_hash, emergency_hash = config.load_hashes(self.engine.config_path)
                supervisor_ready, emergency_ready = valid_hash(supervisor_hash), valid_hash(emergency_hash)
            except ExamError:
                supervisor_ready = emergency_ready = False
            try:
                cfg = config.load(self.engine.config_path)
                ready = cfg.codes_ready
                duration = state["duration_min"] if active else cfg.duration_min
                apps = state["allow_apps"] if active else cfg.allow_apps
                sites = state["allow_sites"] if active else cfg.allow_sites
                extra = "" if ready else "\nKode belum siap. Jalankan set-codes di lingkungan pengembangan."
                self.details.set_text(
                    f"Durasi: {duration} menit\nAplikasi diizinkan: {', '.join(apps) or '(kosong)'}\n"
                    f"Situs diizinkan: {', '.join(sites) or '(kosong)'}{extra}"
                )
            except ExamError as exc:
                ready = False
                self.details.set_text(str(exc))
            remaining = state["remaining_sec"]
            hours, rest = divmod(remaining, 3600)
            minutes, seconds = divmod(rest, 60)
            self.countdown.set_markup(f'<span font_desc="Sans Bold 36">{hours:02d}:{minutes:02d}:{seconds:02d}</span>')
            message = (
                "Override darurat aktif — semua pembatasan ujian dilepas."
                if override else "Ujian aktif — hanya aplikasi dan situs yang diizinkan yang bisa dibuka."
                if active else "Ujian selesai (waktu habis)." if state["end_reason"] == "expired"
                else "Mode Ujian tidak aktif."
            )
            self.status_label.set_text(message)
            self.start_button.set_sensitive(ready and not active)
            self.end_button.set_sensitive(supervisor_ready and active)
            self.emergency_button.set_sensitive(emergency_ready and not override)
            self.reset_button.set_sensitive(supervisor_ready and override)
        except ExamError as exc:
            self.status_label.set_text(f"Gagal membaca/menyimpan status: {exc}")
            self.countdown.set_text("—")
            self.details.set_text("Periksa izin file atau hubungi pengelola VM. Jangan hapus status ujian.")
            for button in (self.start_button, self.end_button, self.emergency_button, self.reset_button):
                button.set_sensitive(False)
        return True

    def on_action(self, _button, action, code_label):
        dialog = Gtk.Dialog(title=code_label, transient_for=self, modal=True)
        dialog.add_button("Batal", Gtk.ResponseType.CANCEL)
        dialog.add_button("Konfirmasi", Gtk.ResponseType.OK)
        dialog.set_default_response(Gtk.ResponseType.OK)
        prompt = Gtk.Entry()
        prompt.set_visibility(False)
        prompt.set_activates_default(True)
        prompt.set_placeholder_text(code_label)
        content = dialog.get_content_area()
        content.set_border_width(12)
        content.add(prompt)
        dialog.show_all()
        response = dialog.run()
        code = prompt.get_text()
        prompt.set_text("")
        dialog.destroy()
        if response != Gtk.ResponseType.OK:
            return
        try:
            getattr(self.engine, action)(code)
            self.feedback.set_text("Perintah berhasil.")
        except ExamError as exc:
            self.feedback.set_text(str(exc))
        finally:
            self.refresh()


def run(engine) -> int:
    initialized, _ = Gtk.init_check()
    if not initialized:
        raise ExamError("Sesi desktop GTK tidak tersedia. Gunakan CLI untuk pengembangan.")
    _load_css()
    window = ExamWindow(engine)
    window.show_all()
    Gtk.main()
    return 0
