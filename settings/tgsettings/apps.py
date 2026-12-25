"""Daftar aplikasi terpasang dari file .desktop, untuk dicentang di Pengaturan.

Yang disimpan ke config adalah nama program dari baris Exec= (mis. "firefox"),
aturan yang sama dengan penegak Mode Ujian (exam-mode/tgexam/enforce.py).
"""

from __future__ import annotations

import os
import shlex
from pathlib import Path

DESKTOP_DIRS = (
    Path("/usr/share/applications"),
    Path("/usr/local/share/applications"),
    Path("/var/lib/snapd/desktop/applications"),
)
# Pembungkus: nama aplikasi sebenarnya tidak bisa dikenali dari sini. Aplikasi
# TouchGrass sendiri berjalan sebagai python3, jadi ikut tersaring.
WRAPPERS = {"sh", "bash", "python3", "python", "exo-open", "xdg-open", "gtk-launch",
            "pkexec", "sudo", "flatpak", "snap", "gio"}
# Bagian desktop: menutupnya merusak sesi, dan saat ujian selalu diizinkan.
DESKTOP_CORE = {"thunar", "xfdesktop", "xfce4-panel", "xfwm4", "xfce4-session"}


def exec_name(exec_line: str) -> str | None:
    try:
        parts = shlex.split(exec_line)
    except ValueError:
        parts = exec_line.split()
    for part in parts:
        name = os.path.basename(part)
        if name == "env" or ("=" in part and not part.startswith("/")):
            continue  # env VAR=nilai program
        return name or None
    return None


def _entry(text: str, lang: str) -> dict:
    """Isi [Desktop Entry] saja (bagian [Desktop Action ...] dilewati)."""
    data: dict = {}
    inside = False
    for line in text.splitlines():
        line = line.strip()
        if line.startswith("["):
            inside = line == "[Desktop Entry]"
        elif inside and "=" in line and not line.startswith("#"):
            key, value = line.split("=", 1)
            data.setdefault(key.strip(), value.strip())
    data["Name"] = data.get(f"Name[{lang}]") or data.get("Name", "")
    return data


def installed_desktop_entries(dirs=DESKTOP_DIRS, lang: str = "id"):
    """Mendeteksi aplikasi beserta lokasi file desktop-nya."""

    found: dict[str, tuple[str, Path]] = {}

    for directory in dirs:
        try:
            files = sorted(Path(directory).glob("*.desktop"))
        except OSError:
            continue

        for file in files:
            try:
                entry = _entry(
                    file.read_text(
                        encoding="utf-8",
                        errors="replace"
                    ),
                    lang
                )
            except OSError:
                continue

            if entry.get("Type", "Application") != "Application":
                continue

            if "true" in (
                entry.get("NoDisplay", "").lower(),
                entry.get("Hidden", "").lower()
            ):
                continue

            name = exec_name(entry.get("Exec", ""))

            if not name or name in WRAPPERS or name in DESKTOP_CORE:
                continue

            label = entry["Name"] or name

            if name not in found or len(label) < len(found[name][0]):
                found[name] = (label, file)

    return found


def installed_apps(dirs=DESKTOP_DIRS, lang: str = "id"):
    """Daftar nama program dan nama tampilan untuk GUI."""

    entries = installed_desktop_entries(dirs, lang)

    return sorted(
        [
            (program, label)
            for program, (label, file) in entries.items()
        ],
        key=lambda item: item[1].lower()
    )