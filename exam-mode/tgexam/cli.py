"""CLI untuk developer, pengawas, dan calon integrasi pemblokir."""
from __future__ import annotations

import argparse
import getpass
import json
import sys
import time

from . import config
from .engine import ExamEngine
from .policy import decision, policy
from .storage import ExamError


def _print(obj):
    print(json.dumps(obj, indent=2, ensure_ascii=False))


def _secret(label: str) -> str:
    # Jangan menerima kode lewat argumen CLI/riwayat shell.
    if not sys.stdin.isatty():
        raise ExamError("Masukkan kode melalui terminal interaktif atau dialog GTK.")
    return getpass.getpass(label + ": ")


def _new_secret(label: str) -> str:
    first = _secret(label)
    if first != _secret("Ulangi " + label.lower()):
        raise ExamError("Konfirmasi kode tidak cocok.")
    return first


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="TouchGrass OS — Exam Mode")
    sub = parser.add_subparsers(dest="command")
    sub.add_parser("gui", help="Buka jendela GTK 3")
    sub.add_parser("status", help="Tampilkan keadaan efektif dan sisa waktu (JSON)")
    sub.add_parser("config", help="Tampilkan konfigurasi tanpa hash")
    cfg = sub.add_parser("configure", help="Atur ujian saat tidak aktif")
    cfg.add_argument("--duration", type=int, metavar="MENIT")
    cfg.add_argument("--apps", nargs="*", metavar="IDENTIFIER")
    cfg.add_argument("--sites", nargs="*", metavar="HOST")
    sub.add_parser("set-codes", help="Siapkan/ubah hash kedua kode secara interaktif")
    sub.add_parser("start", help="Mulai ujian menggunakan kode pengawas")
    sub.add_parser("end", help="Akhiri ujian menggunakan kode pengawas")
    sub.add_parser("emergency", help="Aktifkan override darurat menggunakan kode darurat")
    sub.add_parser("reset-emergency", help="Akhiri override menggunakan kode pengawas")
    sub.add_parser("watch", help="Sinkronkan status ketika deadline berlalu")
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
            _print({
                "duration_min": data.duration_min, "allow_apps": data.allow_apps,
                "allow_sites": data.allow_sites, "codes_ready": data.codes_ready,
            })
        elif command == "configure":
            if args.duration is None and args.apps is None and args.sites is None:
                raise ExamError("Pilih --duration, --apps, atau --sites.")
            current = config.load(engine.config_path)
            old = _secret("Kode pengawas") if current.supervisor_hash else ""
            engine.configure(minutes=args.duration, apps=args.apps, sites=args.sites, supervisor_code=old)
            print("Pengaturan ujian disimpan.")
        elif command == "set-codes":
            current = config.load(engine.config_path)
            old = _secret("Kode pengawas saat ini") if current.supervisor_hash else ""
            supervisor = _new_secret("Kode pengawas baru")
            emergency = _new_secret("Kode darurat baru")
            engine.set_codes(supervisor, emergency, old_supervisor=old)
            print("Hash kedua kode disimpan.")
        elif command == "start":
            engine.start(_secret("Kode pengawas"))
            _print(engine.status())
        elif command == "end":
            engine.end(_secret("Kode pengawas"))
            _print(engine.status())
        elif command == "emergency":
            engine.emergency(_secret("Kode darurat"))
            _print(engine.status())
        elif command == "reset-emergency":
            engine.reset_emergency(_secret("Kode pengawas"))
            _print(engine.status())
        elif command == "watch":
            print(f"Memantau deadline: {engine.status_path}", flush=True)
            last_error = None
            while True:
                try:
                    engine.refresh()
                    last_error = None
                except ExamError as exc:
                    if str(exc) != last_error:
                        print(f"Exam Mode: {exc}", file=sys.stderr, flush=True)
                        last_error = str(exc)
                time.sleep(1)
        elif command == "policy":
            state = engine.current()
            _print(policy(state) if args.app is None and args.site is None else
                   decision(state, app=args.app, site=args.site))
        return 0
    except ExamError as exc:
        print(f"Exam Mode: {exc}", file=sys.stderr)
        return 1
    except (KeyboardInterrupt, EOFError):
        print("\nDibatalkan. Menutup proses tidak mengakhiri ujian.", file=sys.stderr)
        return 130
