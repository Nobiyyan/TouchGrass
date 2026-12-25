#!/usr/bin/env python3
"""Pembuat bunyi TouchGrass Timer (hanya library standar). Hasilnya di tgpomodoro/sounds/.

Jalankan ulang hanya kalau ingin mengubah nadanya:  python3 make_sounds.py
"""

from __future__ import annotations

import math
import wave
from array import array
from pathlib import Path

RATE = 32000
OUT = Path(__file__).resolve().parent / "tgpomodoro" / "sounds"

NOTES = {"C4": 261.63, "G4": 392.00, "A4": 440.00, "C5": 523.25, "D5": 587.33, "E5": 659.26,
         "G5": 783.99, "A5": 880.00, "C6": 1046.50, "E6": 1318.51, "G6": 1567.98}

# Warna suara: [(kelipatan nada, kekuatan, lama gaung dalam detik)]
MARIMBA = [(1, 1.0, 0.75), (2, 0.35, 0.45), (4, 0.30, 0.16), (9.2, 0.08, 0.05)]
BELL = [(1, 1.0, 1.10), (2, 0.55, 0.80), (3, 0.30, 0.50), (4.2, 0.22, 0.32), (5.4, 0.12, 0.20)]

# (mulai detik ke-, nada, kekuatan). Istirahat turun dan santai, fokus naik dan tegas.
BREAK_TUNE = [(0.00, "G5", 0.9), (0.16, "E5", 0.8), (0.32, "C5", 0.9), (0.48, "G4", 0.8),
              (0.80, "C5", 0.8), (0.96, "E5", 0.8), (1.12, "G5", 0.9), (1.28, "C6", 1.0),
              (1.75, "C4", 0.9), (1.75, "G4", 0.7), (1.75, "E5", 0.7), (1.75, "C6", 0.7)]
FOCUS_TUNE = [(0.00, "C5", 0.9), (0.13, "G5", 0.9), (0.26, "C6", 1.0),
              (0.75, "C5", 0.9), (0.88, "G5", 0.9), (1.01, "C6", 1.0), (1.14, "E6", 0.9),
              (1.40, "G5", 0.7), (1.40, "C6", 0.8), (1.40, "G6", 0.8)]


def render(tune, timbre, tail: float) -> array:
    total = int((max(t for t, _, _ in tune) + tail) * RATE)
    mix = [0.0] * total
    for start, note, gain in tune:
        first = int(start * RATE)
        for ratio, level, decay in timbre:
            step = 2 * math.pi * NOTES[note] * ratio / RATE
            if step >= math.pi:  # di atas batas frekuensi rekaman
                continue
            fade = math.exp(-1 / (decay * RATE))
            amp = gain * level
            for i in range(min(total - first, int(decay * 7 * RATE))):
                mix[first + i] += amp * min(1.0, i / 90) * math.sin(step * i)
                amp *= fade
    for delay, level in ((0.043, 0.22), (0.071, 0.18), (0.113, 0.14)):  # gaung ruangan
        shift = int(delay * RATE)
        for i in range(shift, total):
            mix[i] += level * mix[i - shift]
    peak = max(abs(v) for v in mix)
    soft = [math.tanh(1.8 * v / peak) for v in mix]  # dipadatkan supaya terdengar lebih keras
    peak = max(abs(v) for v in soft)
    end = int(0.25 * RATE)
    return array("h", (int(32000 * v / peak * min(1.0, (total - i) / end)) for i, v in enumerate(soft)))


def save(name: str, samples: array) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    with wave.open(str(OUT / f"{name}.wav"), "wb") as f:
        f.setnchannels(1)
        f.setsampwidth(2)
        f.setframerate(RATE)
        f.writeframes(samples.tobytes())


def main() -> None:
    long_tune = BREAK_TUNE + [(t + 2.6, n, g) for t, n, g in BREAK_TUNE]
    save("focus", render(FOCUS_TUNE, BELL, 2.0))
    save("break", render(BREAK_TUNE, MARIMBA, 1.8))
    save("long_break", render(long_tune, MARIMBA, 1.8))


if __name__ == "__main__":
    main()
