"""Notifikasi teks dan bunyi tanda sesi. Kalau perintahnya tidak ada, diam saja (tidak error)."""

from __future__ import annotations

import logging
import shutil
import subprocess
import threading
from pathlib import Path

log = logging.getLogger(__name__)

SOUND_DIR = Path(__file__).resolve().parent / "sounds"  # dibuat oleh make_sounds.py
# Event timer -> nama file bunyi.
SOUNDS = {"focus_started": "focus", "short_break_started": "break", "long_break_started": "long_break"}
# Dicoba berurutan sampai ada yang berhasil. pw-play (PipeWire) tidak bergantung pada setelan
# "event sounds" XFCE, yang bawaannya mati dan membuat canberra-gtk-play diam.
PLAYERS = (["pw-play"], ["paplay"], ["aplay", "-q"], ["canberra-gtk-play", "-f"])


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


def play_sound(event: str) -> bool:
    """Bunyikan tanda untuk event timer. Return False kalau tidak ada bunyi atau pemutarnya."""
    file = SOUND_DIR / f"{SOUNDS.get(event, '')}.wav"
    players = [cmd for cmd in PLAYERS if shutil.which(cmd[0])]
    if event not in SOUNDS or not file.is_file() or not players:
        log.debug("Bunyi %s dilewati", event)
        return False
    # Di thread sendiri supaya jendela timer tidak macet selama bunyi diputar.
    threading.Thread(target=_play_first_working, args=(players, str(file)), daemon=True).start()
    return True


def _play_first_working(players, file: str) -> bool:
    for cmd in players:
        try:
            done = subprocess.run([*cmd, file], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                  stderr=subprocess.DEVNULL, timeout=20)
        except subprocess.TimeoutExpired:
            log.warning("%s macet, bunyi dihentikan", cmd[0])
            return False
        except OSError as e:
            log.warning("Gagal menjalankan %s: %s", cmd[0], e)
            continue
        if done.returncode == 0:
            return True
        log.warning("%s gagal memutar bunyi (kode %s)", cmd[0], done.returncode)
    return False
