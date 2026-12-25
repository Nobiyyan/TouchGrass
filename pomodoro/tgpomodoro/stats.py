"""Catatan Belajar: sesi fokus selesai & total menit (hari ini / minggu ini).

Disimpan lokal saja. Hanya sesi fokus yang selesai penuh yang dicatat
(Engine hanya mengirim event focus_completed saat waktu habis penuh).

Format file: {"days": {"2026-12-09": {"sessions": 3, "minutes": 75}}}
Minggu dihitung Senin-Minggu.
"""

from __future__ import annotations

import json
import logging
import os
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from pathlib import Path

from . import paths

log = logging.getLogger(__name__)


@dataclass(frozen=True)
class Summary:
    sessions: int
    minutes: int


class StudyStats:
    def __init__(self, path: str | Path | None = None):
        self._path = Path(path) if path else paths.stats_path()

    def record_focus_session(self, minutes: int, when: datetime | None = None) -> None:
        when = when or datetime.now()
        days = self._load()
        entry = days.setdefault(when.date().isoformat(), {"sessions": 0, "minutes": 0})
        entry["sessions"] = _as_int(entry.get("sessions")) + 1
        entry["minutes"] = _as_int(entry.get("minutes")) + int(minutes)
        self._save(days)

    def today(self, today: date | None = None) -> Summary:
        today = today or date.today()
        return self._sum(today, today)

    def week(self, today: date | None = None) -> Summary:
        today = today or date.today()
        monday = today - timedelta(days=today.weekday())
        return self._sum(monday, monday + timedelta(days=6))

    # ---------- internal ----------
    def _sum(self, start: date, end: date) -> Summary:
        sessions = minutes = 0
        for key, entry in self._load().items():
            try:
                d = date.fromisoformat(key)
            except ValueError:
                continue
            if start <= d <= end and isinstance(entry, dict):
                sessions += _as_int(entry.get("sessions"))
                minutes += _as_int(entry.get("minutes"))
        return Summary(sessions, minutes)

    def _load(self) -> dict:
        try:
            raw = json.loads(self._path.read_text(encoding="utf-8"))
        except FileNotFoundError:
            return {}
        except (OSError, ValueError) as e:
            log.warning("File catatan %s rusak (%s), dipindah ke .bak", self._path, e)
            try:
                os.replace(self._path, self._path.with_name(self._path.name + ".bak"))
            except OSError:
                pass
            return {}
        days = raw.get("days") if isinstance(raw, dict) else None
        return days if isinstance(days, dict) else {}

    def _save(self, days: dict) -> None:
        self._path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self._path.with_name(self._path.name + ".tmp")
        tmp.write_text(json.dumps({"days": days}), encoding="utf-8")
        os.replace(tmp, self._path)


def _as_int(v) -> int:
    return v if type(v) is int and v >= 0 else 0
