"""Rumput yang tumbuh: makin banyak sesi fokus selesai hari ini, makin tinggi dan rimbun.

Murni logika (tanpa GTK) supaya bisa dites di mana saja. Gambarnya ada di grass.py.
Target harian = jumlah putaran di config (bawaan 4 sesi = rumput penuh).
"""

from __future__ import annotations

import random
from dataclasses import dataclass

BLADE_COUNT = 26
SEED = 7  # posisi helai tetap dari hari ke hari, hanya tinggi dan jumlahnya yang tumbuh


@dataclass(frozen=True)
class Blade:
    x: float       # posisi dasar, 0..1 dari kiri
    height: float  # 0..1 dari tinggi area gambar
    lean: float    # -1..1, arah condong ujung helai
    shade: int     # 0 gelap, 1 sedang, 2 terang (lime)


def progress(sessions: int, goal: int) -> float:
    """0.0 (belum ada sesi) sampai 1.0 (target harian tercapai)."""
    if goal <= 0 or sessions <= 0:
        return 0.0
    return min(1.0, sessions / goal)


def blades(p: float, count: int = BLADE_COUNT, seed: int = SEED) -> list[Blade]:
    """Helai rumput untuk progres p. Beberapa tunas selalu ada; sisanya muncul seiring progres."""
    p = max(0.0, min(1.0, p))
    rng = random.Random(seed)
    result = []
    for i in range(count):
        x = (i + 0.5 + rng.uniform(-0.35, 0.35)) / count
        full = rng.uniform(0.55, 1.0)
        lean = rng.uniform(-1.0, 1.0)
        shade = rng.randrange(3)
        appear = 0.0 if i % 6 == 0 else rng.uniform(0.0, 0.75)
        if p < appear:
            continue
        grow = 1.0 if appear >= 1.0 else (p - appear) / (1.0 - appear)
        result.append(Blade(x=x, height=full * (0.12 + 0.88 * grow), lean=lean, shade=shade))
    return result


def stage_text(sessions: int, goal: int) -> str:
    if sessions <= 0:
        return "Belum ada sesi hari ini. Selesaikan satu sesi fokus untuk menumbuhkan rumputmu."
    if sessions == 1 and goal > 1:
        return "Tunas pertama muncul! Lanjutkan, rumputmu akan makin tinggi."
    if sessions < goal:
        return f"{sessions} dari {goal} sesi. Rumputmu makin tinggi."
    if sessions == goal:
        return "Rumputmu sudah rimbun! Saatnya touch grass beneran."
    return f"Rimbun banget! {sessions} sesi fokus hari ini."
