#!/usr/bin/env python3
"""Pemblokir aplikasi: menutup aplikasi di blocklist.apps selama sesi fokus Pomodoro.

Jalan sebagai service root (touchgrass-appblocker). Daftar aplikasinya diatur di Pengaturan TouchGrass.

    python3 focus_blocker.py            pantau terus (untuk service)
    python3 focus_blocker.py --sekali   satu kali lalu keluar (untuk uji)
"""
import argparse
import json
import logging
import os
import re
import subprocess
import time
from datetime import datetime
from pathlib import Path

import psutil

log = logging.getLogger("app-blocker")

JEDA_DETIK = 2
STATUS_BASI_DETIK = 15  # docs/kontrak.md: status yang lebih tua dianggap timer mati
JEDA_PEMBERITAHUAN_DETIK = 10

# Bagian desktop yang tidak boleh ditutup, walau tertulis di config
DILINDUNGI = {"python3", "bash", "sh", "env", "snap", "flatpak", "sudo", "pkexec", "Xorg", "lightdm",
              "systemd", "dbus-daemon", "xfce4-session", "xfce4-panel", "xfwm4", "xfdesktop", "xfsettingsd",
              "xfconfd", "xfce4-notifyd", "xfce4-power-manager", "xfce4-screensaver", "thunar", "nm-applet"}
# Aplikasi yang nama prosesnya berbeda dengan nama perintahnya
ALIAS = {"libreoffice": {"soffice.bin", "oosplash"}}
# Aplikasi berupa skrip berjalan sebagai "python3 /usr/bin/catfish", jadi nama aslinya ada di argumen
PENERJEMAH = re.compile(r"(python|perl|ruby|node|gjs|bash|dash|sh)[\d.]*")


def config_path() -> Path:
    return Path(os.environ.get("TOUCHGRASS_CONFIG", "/etc/touchgrass/config.json"))


def state_path() -> Path:
    return Path(os.environ.get("TOUCHGRASS_STATE", "/run/touchgrass/state.json"))


def sedang_fokus(path: Path, sekarang=None) -> bool:
    """Aturan docs/kontrak.md: status hilang, rusak, atau basi berarti tidak memblokir."""
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        umur = (sekarang or datetime.now()) - datetime.fromisoformat(data["updated_at"])
        return data["state"] == "focus" and umur.total_seconds() <= STATUS_BASI_DETIK
    except (OSError, ValueError, KeyError, TypeError):
        return False


def baca_target(path: Path) -> set[str]:
    """Nama proses yang harus ditutup, dari blocklist.apps di config."""
    try:
        apps = json.loads(path.read_text(encoding="utf-8"))["blocklist"]["apps"]
    except (OSError, ValueError, KeyError, TypeError):
        return set()
    target = set()
    for app in apps if isinstance(apps, list) else []:
        if isinstance(app, str) and app.strip():
            target |= {app.strip()} | ALIAS.get(app.strip(), set())
    return target - DILINDUNGI


def nama_proses(name, cmdline) -> set[str]:
    """Nama-nama yang mewakili satu proses."""
    cmd = cmdline or []
    nama = {name} | {os.path.basename(c) for c in cmd[:1]}
    if cmd and PENERJEMAH.fullmatch(os.path.basename(cmd[0])):
        skrip = next((c for c in cmd[1:] if not c.startswith("-")), "")
        nama |= {os.path.basename(skrip), os.path.basename(skrip).removesuffix(".py")}
    return nama


def tutup_aplikasi(target: set[str], uid: int) -> set[str]:
    """Tutup semua proses milik `uid` yang termasuk target. Return nama yang ditutup."""
    ditutup = set()
    for p in psutil.process_iter(["name", "cmdline", "uids"]):
        try:
            if p.info["uids"].real != uid:
                continue
            cocok = nama_proses(p.info["name"], p.info["cmdline"]) & target
            if cocok:
                p.terminate()
                ditutup |= cocok
        except (psutil.Error, AttributeError):
            continue
    return ditutup


def beri_tahu(uid: int, gid: int, nama: str) -> None:
    """Pemberitahuan di desktop pengguna itu. Kalau gagal tampil, pemblokiran tetap jalan."""
    try:
        subprocess.run(
            ["notify-send", "-a", "TouchGrass", "-i", "appointment-soon", f"{nama} ditutup",
             "Aplikasi ini diblokir selama sesi fokus."],
            user=uid, group=gid, extra_groups=[], timeout=5, check=False, capture_output=True,
            env={"PATH": "/usr/bin:/bin", "DBUS_SESSION_BUS_ADDRESS": f"unix:path=/run/user/{uid}/bus"},
        )
    except (OSError, subprocess.SubprocessError) as exc:
        log.warning("Pemberitahuan gagal: %s", exc)


class Pemblokir:
    def __init__(self, status: Path, config: Path):
        self.status, self.config = status, config
        self.terakhir: dict[str, float] = {}  # nama -> kapan terakhir diberitahukan

    def sekali(self) -> set[str]:
        if not sedang_fokus(self.status):
            return set()
        target = baca_target(self.config)
        pemilik = self.status.stat()  # yang ditutup hanya aplikasi milik pengguna yang menjalankan timer
        if not target or pemilik.st_uid == 0:
            return set()
        ditutup = tutup_aplikasi(target, pemilik.st_uid)
        kini = time.monotonic()
        for nama in sorted(ditutup):
            # Aplikasi yang lambat tertutup jangan sampai memunculkan pemberitahuan terus-menerus.
            if kini - self.terakhir.get(nama, float("-inf")) >= JEDA_PEMBERITAHUAN_DETIK:
                self.terakhir[nama] = kini
                log.info("%s ditutup (sesi fokus)", nama)
                beri_tahu(pemilik.st_uid, pemilik.st_gid, nama)
        return ditutup


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Pemblokir aplikasi TouchGrass")
    parser.add_argument("--sekali", action="store_true", help="periksa satu kali lalu keluar")
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
    pemblokir = Pemblokir(state_path(), config_path())
    while True:
        try:
            pemblokir.sekali()
        except Exception:
            log.exception("Gagal memeriksa aplikasi")
        if args.sekali:
            return 0
        time.sleep(JEDA_DETIK)


if __name__ == "__main__":
    raise SystemExit(main())
