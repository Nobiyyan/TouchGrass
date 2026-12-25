"""Pengaturan TouchGrass (GTK 3): timer, situs, aplikasi, dan Mode Ujian.

Jalankan:  python3 run_gui.py
Jendela ini berjalan sebagai user biasa. Menyimpan dilakukan save.py lewat pkexec.
"""

from __future__ import annotations

import logging
import sys
import threading
from pathlib import Path

import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
from gi.repository import Gdk, GLib, Gtk, Pango  # noqa: E402

from . import client  # noqa: E402
from .apps import installed_apps  # noqa: E402
from .model import (
    EXAM_DURATION,
    TIMER_LIMITS,
    MAX_AUTOSTART_APPS,
    Draft,
    SettingsError
)  # noqa: E402
from .passwords import (
    get_settings_hash,
    validate_new_password
)

log = logging.getLogger(__name__)

APP_ID = "org.touchgrass.Settings"
APP_BLOCKER_DIR = Path("/opt/touchgrass/app-blocker")

# Palet yang sama dengan Pomodoro dan wallpaper.
CSS = b"""
@define-color tg_bg      #0F2E22;
@define-color tg_card    #163D2C;
@define-color tg_line    #2A5A43;
@define-color tg_accent  #8BD450;
@define-color tg_text    #FFFFFF;
@define-color tg_muted   #C9D8CF;
@define-color tg_danger  #E0705A;

window, dialog, stack, scrolledwindow, viewport { background-color: @tg_bg; color: @tg_text; }
label { color: @tg_text; }
.tg-side { background-color: @tg_card; border-right: 1px solid @tg_line; }
.tg-brand { font-size: 17px; font-weight: 800; padding: 20px 20px 2px 20px; }
.tg-brand-sub { font-size: 12px; color: @tg_muted; padding: 0 20px 14px 20px; }
.tg-side list, .tg-side scrolledwindow, .tg-side viewport { background-color: transparent; border: none; }
.tg-side row { padding: 10px 12px; margin: 2px 10px; border-radius: 10px; background-image: none;
               background-color: transparent; border: none; }
.tg-side row:hover { background-color: @tg_line; }
.tg-side row:selected { background-color: @tg_accent; }
.tg-side row:selected label { color: @tg_bg; font-weight: bold; }

.tg-title { font-size: 22px; font-weight: 800; }
.tg-dim { font-size: 13px; color: @tg_muted; }
.tg-section { font-size: 14px; font-weight: bold; color: @tg_accent; }
.tg-card { background-color: @tg_card; border: 1px solid @tg_line; border-radius: 12px; }
.tg-card viewport, .tg-card list { background-color: transparent; }
.tg-card row { background-color: transparent; background-image: none; padding: 2px 6px 2px 14px;
               border-bottom: 1px solid alpha(@tg_line, 0.6); }
.tg-card row:last-child { border-bottom: none; }
.tg-row { padding: 10px 14px; border-bottom: 1px solid alpha(@tg_line, 0.6); }
.tg-row.last { border-bottom: none; }

entry, spinbutton { background-color: @tg_card; background-image: none; color: @tg_text; caret-color: @tg_accent;
        border: 1px solid @tg_line; border-radius: 10px; box-shadow: none; min-height: 34px; }
entry:focus, spinbutton:focus { border-color: @tg_accent; }
entry selection, spinbutton selection { background-color: @tg_accent; color: @tg_bg; }
spinbutton { background-color: @tg_bg; }
spinbutton entry { background: none; border: none; min-height: 32px; }
spinbutton button { background: none; border: none; border-radius: 0; padding: 0 8px; color: @tg_text; }

button { background-image: none; background-color: @tg_card; color: @tg_text; border: 1px solid @tg_line;
         border-radius: 10px; padding: 7px 16px; box-shadow: none; text-shadow: none; }
button:hover { background-color: shade(@tg_card, 1.25); }
button:disabled, button:disabled label { color: alpha(@tg_muted, 0.45); }
button.suggested-action { background-color: @tg_accent; border-color: @tg_accent; font-weight: bold; }
button.suggested-action label { color: @tg_bg; }
button.suggested-action:hover { background-color: shade(@tg_accent, 1.08); }
button.suggested-action:disabled { background-color: @tg_card; border-color: @tg_line; }
button.suggested-action:disabled label { color: alpha(@tg_muted, 0.45); }
button.tg-flat { background: none; border: none; padding: 4px 8px; color: @tg_muted; }
button.tg-flat:hover { color: @tg_danger; }

switch { background-color: @tg_line; background-image: none; border: none; border-radius: 999px; }
switch:checked { background-color: @tg_accent; }
switch slider { background-color: @tg_text; background-image: none; border: none; border-radius: 999px; }
checkbutton { padding: 6px 0; }
check { background-image: none; background-color: @tg_bg; border: 1px solid @tg_muted; border-radius: 5px;
        color: @tg_bg; box-shadow: none; margin-right: 8px; }
check:checked { background-color: @tg_accent; border-color: @tg_accent; color: @tg_bg; }

.tg-foot { border-top: 1px solid @tg_line; padding: 12px 20px; }
.tg-status { font-size: 13px; color: @tg_muted; }
.tg-status.error { color: @tg_danger; }
.tg-status.ok { color: @tg_accent; }
"""

TIMER_ROWS = (
    ("focus_min", "Lama fokus", "menit"),
    ("short_break_min", "Istirahat pendek", "menit"),
    ("long_break_min", "Istirahat panjang", "menit"),
    ("rounds", "Sesi sebelum istirahat panjang", "sesi"),
)


def _style(widget, *names):
    for name in names:
        widget.get_style_context().add_class(name)
    return widget


def _label(text, *names, **props):
    return _style(Gtk.Label(label=text, xalign=0, **props), *names)


def _vbox(spacing=0):
    return Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=spacing)


def _scroll(child, *names, min_height=0):
    area = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER, min_content_height=min_height)
    area.add(child)
    return _style(area, *names)


class SiteList(Gtk.Box):
    """Kolom isian + daftar situs dengan tombol hapus."""

    def __init__(self, draft, section, key, on_change, min_height=0):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        self._draft, self._where, self._on_change = draft, (section, key), on_change

        self._entry = Gtk.Entry(placeholder_text="Contoh: youtube.com", hexpand=True)
        self._entry.connect("activate", self._add)
        self._entry.connect("changed", lambda _e: self._show_error(""))
        add = Gtk.Button(label="Tambah")
        add.connect("clicked", self._add)
        bar = Gtk.Box(spacing=8)
        bar.pack_start(self._entry, True, True, 0)
        bar.pack_start(add, False, False, 0)

        self._error = _label("", "tg-status", "error", wrap=True, no_show_all=True)
        self._list = Gtk.ListBox(selection_mode=Gtk.SelectionMode.NONE)
        empty = _style(Gtk.Label(label="Belum ada situs.", margin=20), "tg-dim")
        empty.show()
        self._list.set_placeholder(empty)

        self.pack_start(bar, False, False, 0)
        self.pack_start(self._error, False, False, 0)
        self.pack_start(_scroll(self._list, "tg-card", min_height=min_height), True, True, 0)
        for site in draft.values[section][key]:
            self._add_row(site)

    def _show_error(self, text):
        self._error.set_text(text)
        self._error.set_visible(bool(text))

    def _add(self, _widget):
        try:
            site = self._draft.add_site(*self._where, self._entry.get_text())
        except SettingsError as exc:
            self._show_error(str(exc))
            return
        self._entry.set_text("")
        self._add_row(site, first=True)  # paling atas supaya langsung kelihatan
        self._on_change()

    def _add_row(self, site, first=False):
        box = Gtk.Box(spacing=8)
        box.pack_start(_label(site, ellipsize=Pango.EllipsizeMode.END), True, True, 0)
        remove = Gtk.Button.new_from_icon_name("window-close-symbolic", Gtk.IconSize.MENU)
        remove.set_tooltip_text(f"Hapus {site}")
        remove.set_relief(Gtk.ReliefStyle.NONE)
        _style(remove, "tg-flat")
        box.pack_end(remove, False, False, 0)
        row = Gtk.ListBoxRow(activatable=False, selectable=False)
        row.add(box)
        remove.connect("clicked", self._remove, site, row)
        self._list.insert(row, 0 if first else -1)
        row.show_all()

    def _remove(self, _button, site, row):
        self._draft.set_item(*self._where, site, False)
        row.destroy()
        self._on_change()


class AppList(Gtk.Box):
    """Daftar aplikasi terpasang dengan checkbox dan kolom pencarian."""

    def __init__(self, draft, section, key, apps, on_change, min_height=0):
        super().__init__(
            orientation=Gtk.Orientation.VERTICAL,
            spacing=8
        )

        chosen = draft.values[section][key]
        known = {program for program, _name in apps}

        rows = [(p, n, True) for p, n in apps] + [
            (p, p, False) for p in chosen if p not in known
        ]

        rows.sort(
            key=lambda r: (r[0] not in chosen, r[1].lower())
        )

        self._search = Gtk.SearchEntry(
            placeholder_text="Cari aplikasi"
        )

        self._list = Gtk.ListBox(
            selection_mode=Gtk.SelectionMode.NONE
        )

        self._error = _label(
            "",
            "tg-status",
            "error",
            wrap=True,
            no_show_all=True
        )

        self._restoring = False

        def on_toggle(check, program):
            if self._restoring:
                return

            try:
                draft.set_item(
                    section,
                    key,
                    program,
                    check.get_active()
                )

            except SettingsError as exc:
                # Kembalikan checkbox ke keadaan sebelumnya.
                self._restoring = True

                try:
                    check.set_active(
                        program in draft.values[section][key]
                    )
                finally:
                    self._restoring = False

                self._error.set_text(str(exc))
                self._error.show()
                return

            self._error.hide()
            on_change()

        for program, name, installed in rows:
            check = Gtk.CheckButton(
                active=program in chosen
            )

            text = _vbox()

            text.pack_start(
                _label(
                    name,
                    ellipsize=Pango.EllipsizeMode.END
                ),
                False, False, 0
            )

            if not installed:
                text.pack_start(
                    _label("Tidak terpasang", "tg-dim"),
                    False, False, 0
                )

            check.add(text)

            check.connect(
                "toggled",
                on_toggle,
                program
            )

            row = Gtk.ListBoxRow(
                activatable=False,
                selectable=False
            )

            row.search_text = f"{name} {program}".lower()
            row.add(check)

            self._list.add(row)

        empty = _style(
            Gtk.Label(
                label="Tidak ada aplikasi yang cocok.",
                margin=20
            ),
            "tg-dim"
        )

        empty.show()
        self._list.set_placeholder(empty)

        self._list.set_filter_func(
            lambda row:
            self._search.get_text().strip().lower()
            in row.search_text
        )

        self._search.connect(
            "search-changed",
            lambda _e: self._list.invalidate_filter()
        )

        self.pack_start(
            self._search, False, False, 0
        )

        self.pack_start(
            self._error, False, False, 0
        )

        self.pack_start(
            _scroll(
                self._list,
                "tg-card",
                min_height=min_height
            ),
            True, True, 0
        )


class SettingsWindow(Gtk.ApplicationWindow):
    def __init__(self, app):
        super().__init__(application=app, title="Pengaturan TouchGrass", icon_name="preferences-system")
        self.set_default_size(860, 600)
        self.connect("delete-event", self._on_delete)
        self._saving = False
        self._apps = installed_apps()
        self._stack = Gtk.Stack(transition_type=Gtk.StackTransitionType.CROSSFADE, transition_duration=120)

        side = _style(_vbox(), "tg-side")
        side.pack_start(_label("TouchGrass", "tg-brand"), False, False, 0)
        side.pack_start(_label("Pengaturan", "tg-brand-sub"), False, False, 0)
        nav = Gtk.StackSidebar(stack=self._stack)
        nav.set_size_request(210, -1)
        side.pack_start(nav, True, True, 0)

        self._status = _label("", "tg-status", wrap=True)
        self._undo = Gtk.Button(label="Batalkan perubahan")
        self._undo.connect("clicked", lambda _b: self._load())
        self._save = _style(Gtk.Button(label="Simpan"), "suggested-action")
        self._save.connect("clicked", self._on_save)
        foot = _style(Gtk.Box(spacing=10), "tg-foot")
        foot.pack_start(self._status, True, True, 0)
        foot.pack_end(self._save, False, False, 0)
        foot.pack_end(self._undo, False, False, 0)

        right = _vbox()
        right.pack_start(self._stack, True, True, 0)
        right.pack_end(foot, False, False, 0)
        root = Gtk.Box()
        root.pack_start(side, False, False, 0)
        root.pack_start(right, True, True, 0)
        self.add(root)
        self._load()

    # ---------- isi halaman ----------
    def _load(self):
        """Baca config lalu susun ulang semua halaman (awal, setelah simpan, dan saat dibatalkan)."""
        self._error = ""
        try:
            raw = client.load_raw()
        except (OSError, ValueError) as exc:
            log.warning("config.json: %s", exc)
            self._error = "config.json tidak bisa dibaca, jadi perubahan tidak bisa disimpan."
            raw = {}
        self._draft = Draft(raw)
        self._need_code = client.needs_supervisor_code(raw)
        try:
            self._need_password = bool(get_settings_hash(raw))
        except SettingsError as exc:
            self._need_password = False
            self._error = str(exc)

        current = self._stack.get_visible_child_name()
        for child in self._stack.get_children():
            child.destroy()
        for name, title, build in (
            ("timer", "Timer Fokus", self._timer_page),
            ("sites", "Situs Diblokir", self._sites_page),
            ("apps", "Aplikasi Diblokir", self._apps_page),
            ("autostart", "Aplikasi Startup", self._autostart_page),
            ("exam", "Mode Ujian", self._exam_page),
            ("password", "Password", self._password_page),
        ):
            self._stack.add_titled(build(), name, title)
        self._stack.show_all()
        if current:
            self._stack.set_visible_child_name(current)
        self._refresh()

    def _page(self, title, subtitle):
        page = _vbox(14)
        page.set_border_width(24)
        head = _vbox(4)
        head.pack_start(_label(title, "tg-title"), False, False, 0)
        head.pack_start(_label(subtitle, "tg-dim", wrap=True), False, False, 0)
        page.pack_start(head, False, False, 0)
        return page

    def _spin(self, section, key, limits):
        low, high, _default = limits
        spin = Gtk.SpinButton.new_with_range(low, high, 1)
        spin.set_value(self._draft.values[section][key])
        spin.set_numeric(True)

        def put(value):
            self._draft.values[section][key] = value
            self._refresh()

        def typed(widget):  # GTK baru memperbarui nilainya setelah pindah fokus, padahal Simpan sudah mau diklik
            text = widget.get_text().strip()
            if text.isdecimal() and low <= int(text) <= high:
                put(int(text))
        spin.connect("value-changed", lambda widget: put(widget.get_value_as_int()))
        spin.connect("changed", typed)
        return spin

    @staticmethod
    def _row(text, *widgets, last=False):
        row = _style(Gtk.Box(spacing=10), "tg-row", *(["last"] if last else []))
        row.pack_start(_label(text), True, True, 0)
        for widget in widgets:
            widget.set_valign(Gtk.Align.CENTER)
            row.pack_start(widget, False, False, 0)
        return row

    def _timer_page(self):
        page = self._page("Timer Fokus", "Durasi baru dipakai mulai sesi berikutnya.")
        card = _style(_vbox(), "tg-card")
        for key, text, unit in TIMER_ROWS:
            unit_label = _label(unit, "tg-dim", width_chars=6)
            card.pack_start(self._row(text, self._spin("timer", key, TIMER_LIMITS[key]), unit_label), False, False, 0)
        switch = Gtk.Switch(active=self._draft.values["timer"]["break_screen"])

        def toggled(widget, _param):
            self._draft.values["timer"]["break_screen"] = widget.get_active()
            self._refresh()
        switch.connect("notify::active", toggled)
        card.pack_start(self._row("Layar Touch Grass saat istirahat", switch, last=True), False, False, 0)
        page.pack_start(card, False, False, 0)
        return page

    def _sites_page(self):
        page = self._page("Situs Diblokir", "Situs ini tidak bisa dibuka selama sesi fokus berjalan.")
        page.pack_start(SiteList(self._draft, "blocklist", "sites", self._refresh), True, True, 0)
        return page

    def _apps_page(self):
        text = "Aplikasi yang dicentang ditutup selama sesi fokus berjalan."
        if not any(APP_BLOCKER_DIR.rglob("*.py")):
            text = "Pemblokir aplikasi belum terpasang di sistem ini. Pilihan tetap disimpan, tapi belum berpengaruh."
        page = self._page("Aplikasi Diblokir", text)
        page.pack_start(AppList(self._draft, "blocklist", "apps", self._apps, self._refresh), True, True, 0)
        return page

    def _autostart_page(self):
        page = self._page(
            "Aplikasi Startup",
            "Pilih aplikasi yang otomatis dibuka setelah login."
        )

        counter = _label("", "tg-section")

        def update_counter():
            total = len(
                self._draft.values["autostart"]["apps"]
            )

            counter.set_text(
                f"{total} dari {MAX_AUTOSTART_APPS} aplikasi dipilih"
            )

        def on_change():
            update_counter()
            self._refresh()

        update_counter()

        page.pack_start(
            counter,
            False, False, 0
        )

        app_list = AppList(
            self._draft,
            "autostart",
            "apps",
            self._apps,
            on_change
        )

        page.pack_start(
            app_list,
            True, True, 0
        )

        return page

    def _exam_page(self):
        page = self._page("Mode Ujian", "Selama ujian, hanya aplikasi dan situs di bawah ini yang bisa dibuka.")
        card = _style(_vbox(), "tg-card")
        spin = self._spin("exam", "duration_min", EXAM_DURATION)
        card.pack_start(self._row("Lama ujian", spin, _label("menit", "tg-dim", width_chars=6),
                                  last=not self._need_code), False, False, 0)
        self._code = Gtk.Entry(visibility=False, input_purpose=Gtk.InputPurpose.PASSWORD, width_chars=22,
                               placeholder_text="Wajib untuk mengubah")
        self._code.connect("changed", lambda _e: self._refresh())
        if self._need_code:
            card.pack_start(self._row("Kode pengawas", self._code, last=True), False, False, 0)
        page.pack_start(card, False, False, 0)

        page.pack_start(_label("Aplikasi yang diizinkan", "tg-section"), False, False, 0)
        page.pack_start(AppList(self._draft, "exam", "allow_apps", self._apps, self._refresh, 190), False, False, 0)
        page.pack_start(_label("Situs yang diizinkan", "tg-section"), False, False, 0)
        page.pack_start(SiteList(self._draft, "exam", "allow_sites", self._refresh, 130), False, False, 0)
        return _scroll(page)

    def _password_page(self):
        page = self._page(
            "Password Pengaturan",
            "Lindungi perubahan konfigurasi TouchGrass."
        )

        status = (
            "Password aktif."
            if self._need_password
            else "Password belum dibuat. Buat password pertama kamu."
        )

        page.pack_start(
            _label(status, "tg-section", wrap=True),
            False, False, 0
        )

        self._new_password = Gtk.Entry(
            visibility=False,
            input_purpose=Gtk.InputPurpose.PASSWORD,
            max_length=256,
            placeholder_text="Minimal 8 karakter"
        )

        self._confirm_password = Gtk.Entry(
            visibility=False,
            input_purpose=Gtk.InputPurpose.PASSWORD,
            max_length=256,
            placeholder_text="Ulangi password baru"
        )

        self._new_password.connect(
            "changed", lambda _e: self._refresh()
        )

        self._confirm_password.connect(
            "changed", lambda _e: self._refresh()
        )

        card = _style(_vbox(), "tg-card")

        card.pack_start(
            self._row("Password baru", self._new_password),
            False, False, 0
        )

        card.pack_start(
            self._row(
                "Konfirmasi password",
                self._confirm_password,
                last=True
            ),
            False, False, 0
        )

        page.pack_start(card, False, False, 0)

        page.pack_start(
            _label(
                "Password lama akan diminta ketika menyimpan "
                "jika password sudah aktif.",
                "tg-dim",
                wrap=True
            ),
            False, False, 0
        )

        return page

    def _ask_current_password(self):
        dialog = Gtk.Dialog(
            title="Verifikasi Password Pengaturan",
            transient_for=self,
            modal=True
        )

        dialog.add_button("Batal", Gtk.ResponseType.CANCEL)
        dialog.add_button("Lanjutkan", Gtk.ResponseType.OK)

        dialog.set_default_response(Gtk.ResponseType.OK)

        content = dialog.get_content_area()
        content.set_border_width(16)
        content.set_spacing(8)

        content.pack_start(
            _label(
                "Masukkan password pengaturan untuk menyimpan.",
                wrap=True
            ),
            False, False, 0
        )

        entry = Gtk.Entry(
            visibility=False,
            input_purpose=Gtk.InputPurpose.PASSWORD,
            max_length=256,
            activates_default=True
        )

        content.pack_start(entry, False, False, 0)

        dialog.show_all()
        entry.grab_focus()

        try:
            response = dialog.run()

            if response == Gtk.ResponseType.OK:
                return entry.get_text()

            return None

        finally:
            entry.set_text("")
            dialog.destroy()

    def _password_changed(self):
        return bool(
            self._new_password.get_text()
            or self._confirm_password.get_text()
        )

    def _password_error(self):
        if not self._password_changed():
            return ""

        new = self._new_password.get_text()
        confirm = self._confirm_password.get_text()

        try:
            validate_new_password(new)
        except SettingsError as exc:
            return str(exc)

        if new != confirm:
            return "Konfirmasi password tidak cocok."

        return ""

    def _has_changes(self):
        return bool(self._draft.patch) or self._password_changed()

    # ---------- simpan ----------
    def _refresh(self):
        patch = self._draft.patch

        changed = self._has_changes()
        password_error = self._password_error()

        missing_code = (
            "exam" in patch
            and self._need_code
            and not self._code.get_text()
        )

        self._save.set_sensitive(
            changed
            and not (
                missing_code
                or password_error
                or self._error
                or self._saving
            )
        )

        self._undo.set_sensitive(
            changed and not self._saving
        )

        if self._error:
            self._say(self._error, "error")

        elif password_error:
            self._say(password_error, "error")

        elif missing_code:
            self._say(
                "Isi kode pengawas di halaman Mode Ujian "
                "untuk menyimpan."
            )

        else:
            self._say(
                "Ada perubahan yang belum disimpan."
                if changed else ""
            )

    def _say(self, text, kind=None):
        context = self._status.get_style_context()
        for name in ("error", "ok"):
            (context.add_class if name == kind else context.remove_class)(name)
        self._status.set_text(text)

    def _on_save(self, _button):
        if self._saving or not self._save.get_sensitive():
            return

        patch = self._draft.patch
        code = self._code.get_text()

        current = ""

        if self._need_password:
            current = self._ask_current_password()

            if current is None:
                return

            if not current:
                self._say("Masukkan password pengaturan.", "error")
                return

        new = (
            self._new_password.get_text()
            if self._password_changed()
            else None
        )

        self._saving = True
        self._stack.set_sensitive(False)
        self._refresh()
        self._say("Menyimpan...")

        def worker():
            result = client.send(
                patch,
                code,
                settings_password=current,
                new_password=new
            )

            GLib.idle_add(self._on_saved, *result)

        threading.Thread(
            target=worker,
            daemon=True
        ).start()

    def _on_saved(self, ok, message):
        self._saving = False
        self._stack.set_sensitive(True)
        if ok:
            self._load()
        else:
            self._refresh()
        self._say(message, "ok" if ok else "error")
        return False  # idle_add: sekali saja

    def _on_delete(self, *_args):
        if self._saving:
            return True
        if not self._has_changes() or self._error:
            return False
        dialog = Gtk.MessageDialog(transient_for=self, modal=True, message_type=Gtk.MessageType.QUESTION,
                                   text="Tutup tanpa menyimpan?")
        dialog.format_secondary_text("Perubahan yang belum disimpan akan hilang.")
        dialog.add_button("Batal", Gtk.ResponseType.CANCEL)
        dialog.add_button("Tutup", Gtk.ResponseType.OK)
        dialog.set_default_response(Gtk.ResponseType.CANCEL)
        response = dialog.run()
        dialog.destroy()
        return response != Gtk.ResponseType.OK


class App(Gtk.Application):
    def __init__(self):
        super().__init__(application_id=APP_ID)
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
            self._win = SettingsWindow(self)
            self._win.show_all()
        self._win.present()


def main() -> int:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
    return App().run(sys.argv)


if __name__ == "__main__":
    sys.exit(main())
