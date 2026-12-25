"""Penegak Mode Ujian (jalan sebagai root lewat systemd).

Selama ujian aktif (dan tidak ada override darurat):
- Situs: Firefox hanya bisa membuka situs di exam.allow_sites, lewat kebijakan
  WebsiteFilter di /etc/firefox/policies/policies.json. Firefox yang sedang
  terbuka ditutup sekali saat ujian mulai supaya kebijakan langsung berlaku.
- Aplikasi: aplikasi dari menu yang tidak ada di exam.allow_apps ditutup.

Saat ujian selesai, kebijakan situs dicabut (berlaku setelah Firefox dibuka ulang).
Status ujian hanya dibaca, tidak pernah ditulis oleh modul ini.

Jalankan:  python3 -m tgexam.enforce            (loop, untuk service)
           python3 -m tgexam.enforce --once     (satu kali, untuk uji)
           python3 -m tgexam.enforce --cleanup  (cabut kebijakan situs)
"""
from __future__ import annotations

import argparse
import json
import logging
import os
import shlex
import signal
import time
from pathlib import Path

log = logging.getLogger("tgexam.enforce")

FIREFOX_POLICY = Path(os.environ.get("TOUCHGRASS_FIREFOX_POLICY", "/etc/firefox/policies/policies.json"))
DESKTOP_DIRS = (
    Path("/usr/share/applications"),
    Path("/usr/local/share/applications"),
    Path("/var/lib/snapd/desktop/applications"),
)
INTERVAL_SEC = 2.0

# Bagian desktop yang tidak boleh ditutup walau ada di menu.
PROTECTED = {
    "thunar", "xfdesktop", "xfce4-panel", "xfwm4", "xfce4-session", "xfsettingsd",
    "xfconfd", "xfce4-notifyd", "xfce4-power-manager", "xfce4-screensaver",
    "lightdm", "light-locker", "nm-applet", "blueman-applet",
}
# Perintah pembungkus: nama aplikasi aslinya ada di argumen berikutnya, dan
# aplikasi TouchGrass sendiri berjalan sebagai python3.
WRAPPERS = {"env", "sh", "bash", "python3", "python", "exo-open", "xdg-open", "gtk-launch",
            "pkexec", "sudo", "flatpak", "snap", "gio"}
# Nama di allow_apps -> nama proses yang sebenarnya.
ALIASES = {
    "libreoffice": {"soffice.bin", "oosplash", "libreoffice"},
    "soffice": {"soffice.bin", "oosplash"},
}
COMM_MAX = 15  # /proc/<pid>/comm dipotong 15 karakter oleh kernel


# ---------- daftar aplikasi dari menu ----------
def exec_name(exec_line: str) -> str | None:
    """Nama program dari baris Exec= file .desktop (lewati env, VAR=..., dan argumen)."""
    try:
        parts = shlex.split(exec_line)
    except ValueError:
        parts = exec_line.split()
    for part in parts:
        if "=" in part and not part.startswith("/"):
            continue  # VAR=nilai
        name = os.path.basename(part)
        if name == "env":
            continue
        return name or None
    return None


def menu_apps(dirs=DESKTOP_DIRS) -> set[str]:
    names: set[str] = set()
    for d in dirs:
        try:
            files = sorted(d.glob("*.desktop"))
        except OSError:
            continue
        for f in files:
            try:
                text = f.read_text(encoding="utf-8", errors="replace")
            except OSError:
                continue
            in_entry = False
            for line in text.splitlines():
                line = line.strip()
                if line.startswith("["):
                    in_entry = line == "[Desktop Entry]"
                elif in_entry and line.startswith("Exec="):
                    name = exec_name(line[5:])
                    if name and name not in WRAPPERS:
                        names.add(name)
                    break
    return names


def allowed_names(allow_apps) -> set[str]:
    allowed = set(PROTECTED)
    for app in allow_apps:
        app = app.strip()
        allowed.add(app)
        allowed |= ALIASES.get(app, set())
    return {a[:COMM_MAX] for a in allowed}


def blocked_names(allow_apps, apps=None) -> set[str]:
    apps = menu_apps() if apps is None else apps
    allowed = allowed_names(allow_apps)
    return {a[:COMM_MAX] for a in apps} - allowed


# ---------- proses ----------
def user_processes(proc=Path("/proc")):
    """(pid, comm) milik pengguna biasa (uid >= 1000)."""
    for entry in proc.iterdir():
        if not entry.name.isdigit():
            continue
        try:
            uid = entry.stat().st_uid
            if uid < 1000 or uid == 65534:
                continue
            comm = (entry / "comm").read_text().strip()
        except OSError:
            continue
        yield int(entry.name), comm


def kill_matching(names: set[str]) -> list[str]:
    killed = []
    for pid, comm in user_processes():
        if comm in names:
            try:
                os.kill(pid, signal.SIGTERM)
                killed.append(f"{comm}({pid})")
            except OSError:
                pass
    return killed


# ---------- kebijakan Firefox ----------
def site_patterns(allow_sites) -> list[str]:
    """Pola WebsiteFilter: domain dan semua subdomainnya, http maupun https."""
    return [f"*://*.{site}/*" for site in allow_sites]


def _read_policy(path: Path) -> dict:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {"policies": {}}
    except (OSError, ValueError) as exc:
        log.warning("policies.json tidak bisa dibaca (%s), dibuat ulang", exc)
        return {"policies": {}}
    if not isinstance(data, dict) or not isinstance(data.get("policies"), dict):
        return {"policies": {}}
    return data


def _write_policy(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    os.chmod(tmp, 0o644)
    os.replace(tmp, path)


def apply_site_policy(allow_sites, path: Path = FIREFOX_POLICY) -> bool:
    """Pasang WebsiteFilter. Return True kalau file berubah. Kebijakan lain dipertahankan."""
    data = _read_policy(path)
    wanted = {"Block": ["<all_urls>"], "Exceptions": site_patterns(allow_sites)}
    if data["policies"].get("WebsiteFilter") == wanted:
        return False
    data["policies"]["WebsiteFilter"] = wanted
    _write_policy(path, data)
    return True


def remove_site_policy(path: Path = FIREFOX_POLICY) -> bool:
    if not path.exists():
        return False
    data = _read_policy(path)
    if "WebsiteFilter" not in data["policies"]:
        return False
    del data["policies"]["WebsiteFilter"]
    _write_policy(path, data)
    return True


# ---------- loop ----------
def enforce_once(engine) -> bool:
    """Terapkan aturan sesuai status ujian sekarang. Return True kalau ujian sedang ditegakkan."""
    state = engine.current()
    if state.active and not state.emergency_override:
        if apply_site_policy(state.allow_sites):
            killed = kill_matching({"firefox"})
            log.info("Ujian aktif: kebijakan situs dipasang%s",
                     f", Firefox ditutup {killed}" if killed else "")
        killed = kill_matching(blocked_names(state.allow_apps))
        if killed:
            log.info("Aplikasi tidak diizinkan ditutup: %s", ", ".join(killed))
        return True
    if remove_site_policy():
        log.info("Ujian tidak aktif: kebijakan situs dicabut")
    return False


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="python3 -m tgexam.enforce", description="Penegak Mode Ujian")
    parser.add_argument("--once", action="store_true", help="jalankan satu kali lalu keluar")
    parser.add_argument("--cleanup", action="store_true", help="cabut kebijakan situs lalu keluar")
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")

    if args.cleanup:
        remove_site_policy()
        return 0

    from .engine import ExamEngine  # butuh fcntl (Linux); diimpor di sini supaya fungsi lain bisa dites di mana saja
    from .storage import ExamError

    engine = ExamEngine()
    last_error = None
    while True:
        try:
            enforce_once(engine)
            last_error = None
        except ExamError as exc:
            # Status ujian rusak: jangan ubah apa pun, laporkan sekali.
            if str(exc) != last_error:
                log.error("%s", exc)
                last_error = str(exc)
        except Exception:
            log.exception("Gagal menegakkan aturan ujian")
        if args.once:
            return 0
        time.sleep(INTERVAL_SEC)


if __name__ == "__main__":
    raise SystemExit(main())
