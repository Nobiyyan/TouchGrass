"""Siklus Zen Mode yang tersimpan di file, jadi tetap berjalan walau jendela ditutup atau laptop restart.

Tidak menulis state Pomodoro dan tidak memblokir apa pun; itu tugas enforce.py.
"""
from __future__ import annotations

import math
import time
from dataclasses import asdict, dataclass, replace
from pathlib import Path

from . import config
from .paths import config_path, exam_path
from .storage import ExamError, exclusive_lock, read_object, write_object

STATE_VERSION = 1
# Berhenti sebelum waktunya sengaja dibuat repot. Jedanya dijalankan jendela dan CLI, kalimatnya diperiksa stop().
GIVE_UP_WAIT_SEC = 30
GIVE_UP_PHRASE = "saya menyerah"


@dataclass(frozen=True)
class State:
    version: int = STATE_VERSION
    active: bool = False
    started_at: int | None = None
    ends_at: int | None = None
    duration_min: int = 0
    allow_apps: tuple[str, ...] = ()
    allow_sites: tuple[str, ...] = ()
    end_reason: str | None = None
    updated_at: int | None = None

    def effective(self, now: float) -> State:
        if self.active and self.ends_at is not None and now >= self.ends_at:
            return replace(self, active=False, end_reason="expired", updated_at=int(now))
        return self

    def public(self, now: float) -> dict:
        result = asdict(self)
        result["remaining_sec"] = (
            max(0, math.ceil(self.ends_at - now)) if self.active and self.ends_at is not None else 0
        )
        return result


def parse_state(raw: dict) -> State:
    if not raw:
        raise ExamError("Status Zen Mode kosong; periksa file sebelum melanjutkan.")
    try:
        state = State(
            version=raw["version"], active=raw["active"],
            started_at=raw["started_at"], ends_at=raw["ends_at"], duration_min=raw["duration_min"],
            allow_apps=config.string_list(raw["allow_apps"], "allow_apps"),
            allow_sites=config.site_list(raw["allow_sites"]),
            end_reason=raw["end_reason"], updated_at=raw["updated_at"],
        )
        if type(state.version) is not int or state.version != STATE_VERSION:
            raise ValueError("versi status")
        if type(state.active) is not bool:
            raise ValueError("flag aktif")
        if type(state.duration_min) is not int or state.duration_min < 0:
            raise ValueError("durasi")
        for stamp in (state.started_at, state.ends_at, state.updated_at):
            if stamp is not None and (type(stamp) is not int or stamp < 0):
                raise ValueError("timestamp")
        if state.end_reason not in (None, "expired", "stopped"):
            raise ValueError("alasan akhir")
        if state.active:
            if (
                state.end_reason is not None or state.started_at is None
                or state.ends_at is None or state.ends_at <= state.started_at
                or state.updated_at is None or not 1 <= state.duration_min <= config.MAX_DURATION_MIN
            ):
                raise ValueError("status aktif tidak konsisten")
        return state
    except (KeyError, TypeError, ValueError, ExamError) as exc:
        raise ExamError(f"Status Zen Mode tidak valid ({exc}).") from exc


def gives_up(phrase: str) -> bool:
    return " ".join(phrase.split()).lower() == GIVE_UP_PHRASE


class ExamEngine:
    def __init__(self, cfg_path: Path | None = None, status_path: Path | None = None, clock=time.time):
        self.config_path = cfg_path or config_path()
        self.status_path = status_path or exam_path()
        self.clock = clock

    def _read(self) -> State:
        # Hanya file yang BELUM ADA dianggap idle; JSON rusak adalah kesalahan.
        raw = read_object(self.status_path, missing=None)
        if raw is None:
            return State()
        return parse_state(raw)

    def _write(self, state: State) -> None:
        write_object(self.status_path, asdict(state))

    def current(self) -> State:
        """Baca status efektif tanpa mengubah file; aman bagi pembaca eksternal."""
        return self._read().effective(self.clock())

    def status(self) -> dict:
        now = self.clock()
        return self._read().effective(now).public(now)

    def refresh(self) -> State:
        """Commit transisi waktu habis. Dapat dipanggil watcher setelah reboot."""
        old = self._read()
        state = old.effective(self.clock())
        if state == old:
            return state
        with exclusive_lock(self.status_path):
            old = self._read()
            state = old.effective(self.clock())
            if state != old:
                self._write(state)
            return state

    def start(self, minutes: int | None = None) -> State:
        """Mulai sekarang. Tanpa `minutes`, durasi diambil dari config."""
        with exclusive_lock(self.status_path):
            if self._read().effective(self.clock()).active:
                raise ExamError("Zen Mode sudah berjalan.")
            cfg = config.load(self.config_path)
            minutes = cfg.duration_min if minutes is None else config.duration(minutes)
            now = int(self.clock())
            state = State(
                active=True, started_at=now, ends_at=now + minutes * 60, duration_min=minutes,
                allow_apps=cfg.allow_apps, allow_sites=cfg.allow_sites, updated_at=now,
            )
            self._write(state)
            return state

    def stop(self, phrase: str) -> State:
        """Berhenti sebelum waktunya, hanya kalau kalimatnya diketik benar."""
        with exclusive_lock(self.status_path):
            now = self.clock()
            state = self._read().effective(now)
            if not state.active:
                raise ExamError("Zen Mode tidak sedang berjalan.")
            if not gives_up(phrase):
                raise ExamError(f"Kalimatnya belum pas. Ketik: {GIVE_UP_PHRASE}")
            state = replace(state, active=False, end_reason="stopped", updated_at=int(now))
            self._write(state)
            return state

    def configure(self, **options):
        with exclusive_lock(self.status_path):
            if self._read().effective(self.clock()).active:
                raise ExamError("Pengaturan tidak bisa diubah selama Zen Mode berjalan.")
            return config.configure(self.config_path, **options)
