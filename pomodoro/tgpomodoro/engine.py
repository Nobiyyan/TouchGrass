"""Mesin Pomodoro: murni logika, tanpa GUI dan tanpa sleep.

Siklus (default): fokus 25 -> istirahat 5 -> ... sampai putaran ke-4 selesai
-> istirahat panjang 15 -> kembali ke putaran 1.

Cara pakai (GUI/CLI): panggil tick() berkala (mis. tiap 200 ms), dan
start()/pause()/resume()/stop() saat tombol ditekan. Konfirmasi
"Yakin berhenti?" adalah tugas GUI; stop() di sini langsung berhenti.
"""

from __future__ import annotations

import logging
import math
import time
from dataclasses import dataclass
from typing import Callable, Optional

from .config import TimerConfig, load_timer_config

log = logging.getLogger(__name__)

# Fase internal
IDLE = "idle"
FOCUS = "focus"
SHORT_BREAK = "short_break"
LONG_BREAK = "long_break"

# Isi state.json terlambat/macet? Tulis ulang minimal tiap sekian detik (heartbeat)
# supaya pembaca bisa mendeteksi timer yang mati lewat updated_at.
HEARTBEAT_SEC = 5.0

# Teks notifikasi tiap pergantian sesi (GUI: tampilkan + bunyi pendek).
NOTIFICATION_TEXT = {
    "focus_started": "Waktunya fokus",
    "short_break_started": "Waktunya istirahat",
    "long_break_started": "Waktunya istirahat panjang",
}


@dataclass(frozen=True)
class Snapshot:
    state: str          # kontrak: idle | focus | paused | break
    phase: str          # idle | focus | short_break | long_break (tetap terisi saat paused)
    remaining_sec: int
    round: int          # putaran fokus yang sedang/baru berjalan (1..rounds)


@dataclass(frozen=True)
class Event:
    name: str           # focus_started, focus_completed, short_break_started,
                        # long_break_started, paused, resumed, stopped
    snapshot: Snapshot
    focus_minutes: Optional[int] = None   # hanya untuk focus_completed


def label(snapshot: Snapshot) -> str:
    """Tulisan untuk kotak timer: "Fokus" / "Istirahat" (+ "Dijeda")."""
    base = {FOCUS: "Fokus", SHORT_BREAK: "Istirahat", LONG_BREAK: "Istirahat", IDLE: "Siap"}[snapshot.phase]
    return f"{base} (dijeda)" if snapshot.state == "paused" else base


class Engine:
    def __init__(
        self,
        config_loader: Callable[[], TimerConfig] = load_timer_config,
        state_writer=None,
        clock: Callable[[], float] = time.monotonic,
    ):
        self._load = config_loader
        self._writer = state_writer
        self._clock = clock
        self._listeners: list[Callable[[Event], None]] = []

        self._phase = IDLE
        self._paused = False
        self._round = 1
        self._total = 0.0
        self._remaining = 0.0
        self._last = 0.0

        self._last_key = None
        self._last_write_at = 0.0

    # ---------- info ----------
    @property
    def snapshot(self) -> Snapshot:
        if self._phase == IDLE:
            state = "idle"
        elif self._paused:
            state = "paused"
        elif self._phase == FOCUS:
            state = "focus"
        else:
            state = "break"
        remaining = 0 if self._phase == IDLE else math.ceil(max(self._remaining, 0.0))
        return Snapshot(state=state, phase=self._phase, remaining_sec=remaining, round=self._round)

    def subscribe(self, callback: Callable[[Event], None]) -> None:
        self._listeners.append(callback)

    # ---------- perintah (return True kalau berpengaruh) ----------
    def start(self) -> bool:
        if self._phase != IDLE:
            return False
        self._round = 1
        self._begin(FOCUS)
        self._publish(force=True)
        return True

    def pause(self) -> bool:
        if self._phase == IDLE or self._paused:
            return False
        self._consume()
        self._paused = True
        self._emit("paused")
        self._publish(force=True)
        return True

    def resume(self) -> bool:
        if not self._paused:
            return False
        self._paused = False
        self._last = self._clock()
        self._emit("resumed")
        self._publish(force=True)
        return True

    def toggle_pause(self) -> bool:
        return self.resume() if self._paused else self.pause()

    def stop(self) -> bool:
        """Hentikan sesi. Sesi fokus yang dihentikan TIDAK dihitung selesai."""
        if self._phase == IDLE:
            return False
        self._phase = IDLE
        self._paused = False
        self._round = 1
        self._total = self._remaining = 0.0
        self._emit("stopped")
        self._publish(force=True)
        return True

    def tick(self) -> Snapshot:
        self._consume()
        self._publish()
        return self.snapshot

    # ---------- internal ----------
    def _consume(self) -> None:
        now = self._clock()
        if self._phase == IDLE or self._paused:
            self._last = now
            return
        self._remaining -= now - self._last
        self._last = now
        if self._remaining <= 0:
            self._advance()

    def _advance(self) -> None:
        cfg = self._load()  # baca ulang: perubahan dari Panel Pengaturan berlaku di sesi berikutnya
        if self._phase == FOCUS:
            self._emit("focus_completed", focus_minutes=round(self._total / 60))
            self._begin(LONG_BREAK if self._round >= cfg.rounds else SHORT_BREAK, cfg)
        else:
            self._round = 1 if self._phase == LONG_BREAK else self._round + 1
            self._begin(FOCUS, cfg)

    def _begin(self, phase: str, cfg: TimerConfig | None = None) -> None:
        cfg = cfg or self._load()
        minutes = {FOCUS: cfg.focus_min, SHORT_BREAK: cfg.short_break_min, LONG_BREAK: cfg.long_break_min}[phase]
        self._phase = phase
        self._total = self._remaining = minutes * 60.0
        self._last = self._clock()
        self._emit({FOCUS: "focus_started", SHORT_BREAK: "short_break_started", LONG_BREAK: "long_break_started"}[phase])

    def _emit(self, name: str, focus_minutes: Optional[int] = None) -> None:
        event = Event(name, self.snapshot, focus_minutes)
        for cb in list(self._listeners):
            try:
                cb(event)
            except Exception:  # satu listener rusak tidak boleh mematikan timer
                log.exception("Listener gagal untuk event %s", name)

    def _publish(self, force: bool = False) -> None:
        if self._writer is None:
            return
        snap = self.snapshot
        key = (snap.state, snap.remaining_sec, snap.round)
        now = self._clock()
        if not (force or key != self._last_key or now - self._last_write_at >= HEARTBEAT_SEC):
            return
        if self._writer.write(snap) is not False:
            self._last_key = key
            self._last_write_at = now
