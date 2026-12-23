"""Notifikasi teks dan bunyi pendek. Kalau perintahnya tidak ada, diam saja (tidak error)."""

from __future__ import annotations

import logging
import shutil
import subprocess

log = logging.getLogger(__name__)


def _run(cmd: list[str]) -> bool:
    if shutil.which(cmd[0]) is None:
        log.debug("%s tidak ditemukan, dilewati", cmd[0])
        return False
    try:
        subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except OSError as e:
        log.warning("Gagal menjalankan %s: %s", cmd[0], e)
        return False
    return True


def notify(text: str, title: str = "TouchGrass") -> bool:
    """Notifikasi tulisan lewat notify-send (paket libnotify-bin)."""
    return _run(["notify-send", "-a", "TouchGrass", "-t", "5000", title, text])


def play_sound() -> bool:
    """Bunyi pendek lewat canberra-gtk-play (paket gnome-session-canberra)."""
    return _run(["canberra-gtk-play", "-i", "message"])
