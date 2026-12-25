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


def needs_supervisor_code(raw: dict) -> bool:
    exam = raw.get("exam")
    return isinstance(exam, dict) and bool(exam.get("supervisor_hash"))


def _command() -> list[str]:
    if "TOUCHGRASS_CONFIG" in os.environ:  # uji coba tanpa root: tulis langsung ke file itu
        return [sys.executable, "-m", "tgsettings.save"]
    return ["pkexec", HELPER]


def send(
    patch: dict,
    code: str = "",
    *,
    settings_password: str = "",
    new_password: str | None = None
) -> tuple[bool, str]:

    data = {
        "patch": patch,
        "supervisor_code": code,
        "settings_password": settings_password
    }

    if new_password is not None:
        data["new_password"] = new_password

    request = json.dumps(data)

    try:
        done = subprocess.run(
            _command(),
            input=request,
            capture_output=True,
            text=True,
            cwd=ROOT
        )

    except OSError as exc:
        return False, f"Gagal menyimpan: {exc.strerror or exc}"

    if done.returncode == 0:
        return True, "Tersimpan."

    if done.returncode == 126:
        return False, "Dibatalkan. Perubahan belum disimpan."

    if done.returncode == 127:
        return False, "Belum diizinkan. Perubahan belum disimpan."

    lines = done.stderr.strip().splitlines()

    return False, lines[-1] if lines else "Gagal menyimpan."