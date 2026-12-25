"""Membaca section "timer" dari config.json (ditulis settings, dibaca pomodoro)."""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass, fields
from pathlib import Path

from . import paths

log = logging.getLogger(__name__)


@dataclass(frozen=True)
class TimerConfig:
    focus_min: int = 25
    short_break_min: int = 5
    long_break_min: int = 15
    rounds: int = 4


def load_timer_config(path: str | Path | None = None) -> TimerConfig:
    """Baca config timer. File hilang/rusak atau nilai tidak valid -> pakai bawaan."""
    path = Path(path) if path else paths.config_path()
    defaults = TimerConfig()

    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return defaults
    except (OSError, ValueError) as e:
        log.warning("Config %s tidak bisa dibaca (%s), pakai nilai bawaan", path, e)
        return defaults

    section = raw.get("timer") if isinstance(raw, dict) else None
    if not isinstance(section, dict):
        return defaults

    values = {}
    for f in fields(TimerConfig):
        default = getattr(defaults, f.name)
        v = section.get(f.name, default)
        # type(v) is int menolak bool (True lolos isinstance int)
        if type(v) is int and v >= 1:
            values[f.name] = v
        else:
            log.warning("timer.%s=%r tidak valid, pakai %s", f.name, v, default)
            values[f.name] = default
    return TimerConfig(**values)


def load_break_screen_enabled(path: str | Path | None = None) -> bool:
    """timer.break_screen di config.json: tampilkan Layar Touch Grass saat istirahat.

    Bawaan True. Hanya nilai false (boolean) yang mematikan; file hilang/rusak -> True.
    """
    path = Path(path) if path else paths.config_path()
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return True
    section = raw.get("timer") if isinstance(raw, dict) else None
    if isinstance(section, dict) and section.get("break_screen") is False:
        return False
    return True
