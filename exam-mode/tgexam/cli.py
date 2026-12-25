"""Perintah Zen Mode untuk developer dan pengujian. Tanpa perintah = buka jendela."""
from __future__ import annotations

import argparse
import json
import sys
import time

from . import config
from .engine import GIVE_UP_PHRASE, GIVE_UP_WAIT_SEC, ExamEngine
from .policy import decision, policy
from .storage import ExamError


def _print(obj):
    print(json.dumps(obj, indent=2, ensure_ascii=False))


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="python3 -m tgexam", description="TouchGrass OS — Zen Mode")
    sub = parser.add_subparsers(dest="command")
    sub.add_parser("gui", help="Buka jendela GTK 3")
    sub.add_parser("status", help="Tampilkan keadaan efektif dan sisa waktu (JSON)")
    sub.add_parser("config", help="Tampilkan durasi, aplikasi, dan situs yang diizinkan (JSON)")
    cfg = sub.add_parser("configure", help="Ubah pengaturan saat Zen Mode tidak berjalan")
    cfg.add_argument("--duration", type=int, metavar="MENIT")
    cfg.add_argument("--apps", nargs="*", metavar="IDENTIFIER")
    cfg.add_argument("--sites", nargs="*", metavar="HOST")
    start = sub.add_parser("start", help="Mulai Zen Mode")
    start.add_argument("--minutes", type=int, metavar="MENIT", help="bawaan: durasi di config")
    sub.add_parser("stop", help="Berhenti sebelum waktunya (tunggu, lalu ketik kalimatnya)")
    sub.add_parser("watch", help="Sinkronkan status ketika waktunya habis")
    pol = sub.add_parser("policy", help="Baca usulan antarmuka kebijakan pemblokir")
    checks = pol.add_mutually_exclusive_group()
    checks.add_argument("--app", help="Periksa identifier aplikasi")
    checks.add_argument("--site", help="Periksa hostname atau URL HTTP(S)")
    args = parser.parse_args(argv)

    engine = ExamEngine()
    try:
        command = args.command or "gui"
        if command == "gui":
            try:
                from .gui import run
            except (ImportError, ValueError):
                raise ExamError("GTK 3 belum tersedia; pasang python3-gi dan gir1.2-gtk-3.0 di Xubuntu.")
            return run(engine)
        if command == "status":
            _print(engine.status())
        elif command == "config":
            data = config.load(engine.config_path)
            _print({"duration_min": data.duration_min, "allow_apps": data.allow_apps, "allow_sites": data.allow_sites})
        elif command == "configure":
            if args.duration is None and args.apps is None and args.sites is None:
                raise ExamError("Pilih --duration, --apps, atau --sites.")
            engine.configure(minutes=args.duration, apps=args.apps, sites=args.sites)
            print("Pengaturan Zen Mode disimpan.")
        elif command == "start":
            engine.start(args.minutes)
            _print(engine.status())
        elif command == "stop":
            if not engine.current().active:
                raise ExamError("Zen Mode tidak sedang berjalan.")
            print(f"Tunggu {GIVE_UP_WAIT_SEC} detik dulu. Ctrl+C kalau tidak jadi berhenti.", flush=True)
            time.sleep(GIVE_UP_WAIT_SEC)
            engine.stop(input(f"Masih mau berhenti? Ketik: {GIVE_UP_PHRASE}\n> "))
            _print(engine.status())
        elif command == "watch":
            print(f"Memantau waktu habis: {engine.status_path}", flush=True)
            last_error = None
            while True:
                try:
                    engine.refresh()
                    last_error = None
                except ExamError as exc:
                    if str(exc) != last_error:
                        print(f"Zen Mode: {exc}", file=sys.stderr, flush=True)
                        last_error = str(exc)
                time.sleep(1)
        elif command == "policy":
            state = engine.current()
            _print(policy(state) if args.app is None and args.site is None else
                   decision(state, app=args.app, site=args.site))
        return 0
    except ExamError as exc:
        print(f"Zen Mode: {exc}", file=sys.stderr)
        return 1
    except (KeyboardInterrupt, EOFError):
        print("\nDibatalkan. Zen Mode yang sedang berjalan tidak berubah.", file=sys.stderr)
        return 130
