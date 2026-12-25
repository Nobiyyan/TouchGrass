"""Runner teks untuk menguji timer tanpa GUI.

  python -m tgpomodoro            # jalan normal
  python -m tgpomodoro --speed 60 # waktu 60x lebih cepat (uji siklus & blokir)

Perintah (ketik lalu Enter): s=mulai, p=jeda/lanjut, x=berhenti, q=keluar
"""

from __future__ import annotations

import argparse
import logging
import queue
import sys
import threading
import time

from .engine import NOTIFICATION_TEXT, Engine, label
from .state_file import StateWriter
from .stats import StudyStats


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="python -m tgpomodoro", description="Pomodoro Timer TouchGrass (mode teks)")
    parser.add_argument("--speed", type=float, default=1.0, help="percepat waktu N kali (hanya untuk uji)")
    args = parser.parse_args(argv)
    if args.speed <= 0:
        parser.error("--speed harus > 0")

    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")

    stats = StudyStats()
    writer = StateWriter()
    engine = Engine(state_writer=writer, clock=lambda: time.monotonic() * args.speed)

    def on_event(ev):
        text = NOTIFICATION_TEXT.get(ev.name)
        if text:
            print(f"\n[{text}]")
        if ev.name == "focus_completed" and ev.focus_minutes:
            stats.record_focus_session(ev.focus_minutes)
            t, w = stats.today(), stats.week()
            print(f"\nSesi selesai. Hari ini: {t.sessions} sesi/{t.minutes} menit | Minggu ini: {w.minutes} menit")

    engine.subscribe(on_event)

    commands: queue.Queue[str] = queue.Queue()

    def read_input():
        for line in sys.stdin:
            commands.put(line.strip().lower())

    threading.Thread(target=read_input, daemon=True).start()

    print(f"Status ditulis ke: {writer.path}")
    print("Perintah: s=mulai, p=jeda/lanjut, x=berhenti, q=keluar")
    last_line = ""
    try:
        while True:
            while not commands.empty():
                cmd = commands.get_nowait()
                if cmd == "q":
                    return 0
                elif cmd == "s":
                    engine.start()
                elif cmd == "p":
                    engine.toggle_pause()
                elif cmd == "x":
                    engine.stop()

            snap = engine.tick()
            mm, ss = divmod(snap.remaining_sec, 60)
            line = f"{label(snap)} | putaran {snap.round} | {mm:02d}:{ss:02d}"
            if line != last_line:
                print("\r" + line.ljust(50), end="", flush=True)
                last_line = line
            time.sleep(0.2)
    except KeyboardInterrupt:
        return 0
    finally:
        engine.stop()  # tulis state "idle" supaya pemblokir tidak menyangkut
        print()
