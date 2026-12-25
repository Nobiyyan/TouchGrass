"""Menerjemahkan Snapshot timer menjadi isi tampilan (tanpa GTK, jadi bisa dites di mana saja)."""

from __future__ import annotations

from dataclasses import dataclass

from .config import TimerConfig
from .engine import Snapshot, label

# Warna titik status, serasi dengan palet TouchGrass di gui.py.
COLORS = {
    "idle": "#C9D8CF",
    "focus": "#8BD450",
    "paused": "#F2C14E",
    "break": "#5CC8E0",
}


@dataclass(frozen=True)
class View:
    title: str          # "Fokus", "Fokus (dijeda)", "Istirahat", "Siap"
    color: str          # warna titik status
    round_text: str     # "Putaran 2 dari 4"
    time_text: str      # "18:42"
    main_text: str      # tombol utama: Mulai / Jeda / Lanjut
    main_primary: bool  # tombol utama ditonjolkan (Mulai, Lanjut)
    show_stop: bool     # tombol Berhenti hanya tampil saat sesi berjalan


def format_time(seconds: int) -> str:
    minutes, secs = divmod(max(seconds, 0), 60)
    return f"{minutes:02d}:{secs:02d}"


def build_view(snap: Snapshot, cfg: TimerConfig) -> View:
    # Saat idle, tampilkan durasi fokus dari config (mis. 25:00), bukan 00:00.
    seconds = cfg.focus_min * 60 if snap.state == "idle" else snap.remaining_sec
    return View(
        title=label(snap),
        color=COLORS[snap.state],
        round_text=f"Putaran {snap.round} dari {max(cfg.rounds, snap.round)}",
        time_text=format_time(seconds),
        main_text={"idle": "Mulai", "paused": "Lanjut"}.get(snap.state, "Jeda"),
        main_primary=snap.state in ("idle", "paused"),
        show_stop=snap.state != "idle",
    )
