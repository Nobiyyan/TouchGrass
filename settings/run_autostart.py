"""Menjalankan aplikasi pilihan pengguna ketika login TouchGrass OS."""

from __future__ import annotations

import logging
import os
import sys
import time

from tgsettings.apps import installed_desktop_entries
from tgsettings.client import load_raw
from tgsettings.model import current_values

log = logging.getLogger(__name__)


def start_apps(raw, catalog, launch, exam_active):
    """Menjalankan aplikasi terpilih yang tersedia."""

    selected = current_values(raw)["autostart"]["apps"]
    started = []

    for program in selected:

        if exam_active():
            log.info("Autostart dihentikan karena Mode Ujian aktif.")
            break

        entry = catalog.get(program)

        if entry is None:
            log.warning("Aplikasi tidak ditemukan: %s", program)
            continue

        _label, desktop_file = entry

        try:
            if launch(desktop_file):
                started.append(program)
                log.info("Membuka aplikasi: %s", program)
            else:
                log.warning("Gagal membuka aplikasi: %s", program)

        except Exception as exc:
            log.warning(
                "Gagal membuka %s: %s",
                program,
                exc
            )

    return started


def main() -> int:
    logging.basicConfig(
        level=logging.INFO,
        format="%(levelname)s: %(message)s"
    )

    if not sys.platform.startswith("linux"):
        log.error("Autostart hanya berjalan di Linux.")
        return 1

    if os.geteuid() == 0:
        log.error("Autostart harus dijalankan sebagai user biasa.")
        return 1

    try:
        raw = load_raw()
    except (OSError, ValueError) as exc:
        log.error("Konfigurasi tidak bisa dibaca: %s", exc)
        return 1

    # Import khusus Linux.
    import gi

    gi.require_version("Gio", "2.0")
    from gi.repository import Gio

    from tgsettings.save import exam_running, exam_path

    catalog = installed_desktop_entries()

    def launch(desktop_file):
        app = Gio.DesktopAppInfo.new_from_filename(
            str(desktop_file)
        )

        if app is None:
            return False

        return app.launch([], None)

    def exam_active():
        return exam_running(
            exam_path(),
            time.time()
        )

    start_apps(
        raw,
        catalog,
        launch,
        exam_active
    )

    return 0


if __name__ == "__main__":
    sys.exit(main())