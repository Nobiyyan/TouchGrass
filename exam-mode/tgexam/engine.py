"""Siklus ujian persisten. Tidak menulis state Pomodoro atau menjalankan blokir OS."""
from __future__ import annotations

import math
import time
from dataclasses import asdict, dataclass, replace
from pathlib import Path

from . import config
from .paths import config_path, exam_path
from .security import verify
from .storage import ExamError, exclusive_lock, read_object, write_object

STATE_VERSION = 1


@dataclass(frozen=True)
class State:
    version: int = STATE_VERSION
    active: bool = False
    started_at: int | None = None
    ends_at: int | None = None
    duration_min: int = 0
    allow_apps: tuple[str, ...] = ()
    allow_sites: tuple[str, ...] = ()
    emergency_override: bool = False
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
        raise ExamError("Status ujian kosong; periksa file sebelum melanjutkan.")
    try:
        state = State(
            version=raw["version"], active=raw["active"],
            started_at=raw["started_at"], ends_at=raw["ends_at"], duration_min=raw["duration_min"],
            allow_apps=config.string_list(raw["allow_apps"], "allow_apps"),
            allow_sites=config.site_list(raw["allow_sites"]),
            emergency_override=raw["emergency_override"], end_reason=raw["end_reason"],
            updated_at=raw["updated_at"],
        )
        if type(state.version) is not int or state.version != STATE_VERSION:
            raise ValueError("versi status")
        if type(state.active) is not bool or type(state.emergency_override) is not bool:
            raise ValueError("flag aktif/darurat")
        if type(state.duration_min) is not int or state.duration_min < 0:
            raise ValueError("durasi")
        for stamp in (state.started_at, state.ends_at, state.updated_at):
            if stamp is not None and (type(stamp) is not int or stamp < 0):
                raise ValueError("timestamp")
        if state.end_reason not in (None, "expired", "supervisor", "emergency"):
            raise ValueError("alasan akhir")
        if state.active:
            if (
                state.emergency_override or state.end_reason is not None or state.started_at is None
                or state.ends_at is None or state.ends_at <= state.started_at
                or state.updated_at is None or not 1 <= state.duration_min <= config.MAX_DURATION_MIN
            ):
                raise ValueError("status aktif tidak konsisten")
        return state
    except (KeyError, TypeError, ValueError, ExamError) as exc:
        raise ExamError(f"Status ujian tidak valid ({exc}); jangan hapus sembarang.") from exc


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

    def start(self, code: str) -> State:
        with exclusive_lock(self.status_path):
            now = self.clock()
            state = self._read().effective(now)
            if state.active:
                raise ExamError("Ujian sudah aktif; tidak dapat dimulai ulang.")
            cfg = config.load(self.config_path)
            if not cfg.codes_ready:
                raise ExamError("Konfigurasikan kedua kode dengan format hash yang didukung.")
            config.check_supervisor(cfg, code)
            now = self.clock()
            state = State(
                active=True, started_at=int(now), ends_at=math.ceil(now + cfg.duration_min * 60),
                duration_min=cfg.duration_min, allow_apps=cfg.allow_apps,
                allow_sites=cfg.allow_sites, updated_at=int(now),
            )
            self._write(state)
            return state

    def end(self, code: str) -> State:
        with exclusive_lock(self.status_path):
            now = self.clock()
            old = self._read()
            state = old.effective(now)
            if not state.active:
                if old != state:
                    self._write(state)
                raise ExamError("Tidak ada ujian yang aktif.")
            config.check_supervisor_hash(config.load_hashes(self.config_path)[0], code)
            state = replace(state, active=False, end_reason="supervisor", updated_at=int(now))
            self._write(state)
            return state

    def emergency(self, code: str) -> State:
        with exclusive_lock(self.status_path):
            now = self.clock()
            emergency_hash = config.load_hashes(self.config_path)[1]
            if not verify(code, emergency_hash):
                raise ExamError("Kode darurat salah atau belum dikonfigurasi.")
            state = replace(
                self._read().effective(now), active=False, emergency_override=True,
                end_reason="emergency", updated_at=int(now),
            )
            self._write(state)
            return state

    def reset_emergency(self, code: str) -> State:
        with exclusive_lock(self.status_path):
            now = self.clock()
            state = self._read().effective(now)
            if not state.emergency_override:
                raise ExamError("Override darurat tidak sedang aktif.")
            config.check_supervisor_hash(config.load_hashes(self.config_path)[0], code)
            state = replace(state, emergency_override=False, updated_at=int(now))
            self._write(state)
            return state

    def configure(self, **options):
        with exclusive_lock(self.status_path):
            if self._read().effective(self.clock()).active:
                raise ExamError("Konfigurasi ujian tidak dapat diubah saat ujian aktif.")
            return config.configure(self.config_path, **options)

    def set_codes(self, supervisor: str, emergency: str, *, old_supervisor="") -> None:
        with exclusive_lock(self.status_path):
            if self._read().effective(self.clock()).active:
                raise ExamError("Kode tidak dapat diubah saat ujian aktif.")
            config.set_codes(self.config_path, supervisor, emergency, old_supervisor=old_supervisor)
