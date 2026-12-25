"""Sisi GUI (user biasa): baca config.json dan kirim perubahan ke penyimpan root."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

HELPER = "/usr/local/sbin/touchgrass-settings-save"
ROOT = Path(__file__).resolve().parents[1]


def config_path() -> Path:
    return Path(os.environ.get("TOUCHGRASS_CONFIG", "/etc/touchgrass/config.json"))


def load_raw() -> dict:
    """OSError / ValueError kalau file tidak ada atau rusak."""
    raw = json.loads(config_path().read_text(encoding="utf-8"))
    if not isinstance(raw, dict):
        raise ValueError("bukan objek JSON")
    return raw


def _command() -> list[str]:
    if "TOUCHGRASS_CONFIG" in os.environ:  # uji coba tanpa root: tulis langsung ke file itu
        return [sys.executable, "-m", "tgsettings.save"]
    return ["pkexec", HELPER]


def send(patch: dict) -> tuple[bool, str]:
    """(berhasil, pesan). Menunggu dialog kata sandi, jadi panggil dari thread."""
    request = json.dumps({"patch": patch})
    try:
        done = subprocess.run(_command(), input=request, capture_output=True, text=True, cwd=ROOT)
    except OSError as exc:
        return False, f"Gagal menyimpan: {exc.strerror or exc}"
    if done.returncode == 0:
        return True, "Tersimpan."
    if done.returncode == 126:  # pkexec: dialog kata sandi ditutup
        return False, "Dibatalkan. Perubahan belum disimpan."
    if done.returncode == 127:  # pkexec: tidak diizinkan atau penyimpan tidak ada
        return False, "Belum diizinkan. Perubahan belum disimpan."
    lines = done.stderr.strip().splitlines()
    return False, lines[-1] if lines else "Gagal menyimpan."
