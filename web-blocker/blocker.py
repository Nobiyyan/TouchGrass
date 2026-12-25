#!/usr/bin/env python3
"""TouchGrass OS - Website Blocker (modul web-blocker).

Membaca daftar situs dari TOUCHGRASS_CONFIG (/etc/touchgrass/config.json)
dan status Pomodoro dari TOUCHGRASS_STATE (/run/touchgrass/state.json).
Blokir aktif hanya ketika state == "focus" dan updated_at <= 15 detik.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse

DEFAULT_CONFIG_PATH = "/etc/touchgrass/config.json"
DEFAULT_STATE_PATH = "/run/touchgrass/state.json"
DEFAULT_HOSTS_PATH = "/etc/hosts"
MAX_STATE_AGE_SEC = 15.0

MARKER_START = "# >>> TOUCHGRASS START"
MARKER_END = "# <<< TOUCHGRASS END"
BLOCK_IP_V4 = "127.0.0.1"
BLOCK_IP_V6 = "::1"


def get_config_path() -> Path:
    return Path(os.environ.get("TOUCHGRASS_CONFIG", DEFAULT_CONFIG_PATH))


def get_state_path() -> Path:
    return Path(os.environ.get("TOUCHGRASS_STATE", DEFAULT_STATE_PATH))


def get_hosts_path() -> Path:
    env_hosts = os.environ.get("TOUCHGRASS_HOSTS")
    if env_hosts:
        return Path(env_hosts)
    if os.name == "nt":
        raise RuntimeError(
            "Di Windows, wajib set TOUCHGRASS_HOSTS ke file hosts dummy "
            "agar file sistem Windows tidak tersentuh."
        )
    return Path(DEFAULT_HOSTS_PATH)


def normalize_domain(raw: str) -> str | None:
    """Bersihkan URL/domain menjadi hostname lowercase tanpa protokol/path/port."""
    text = raw.strip().lower()
    if not text or text.startswith("#"):
        return None
    if "://" not in text:
        text = "http://" + text
    try:
        host = (urlparse(text).hostname or "").strip(".")
    except ValueError:  # alamat rusak, mis. "http://[salah": lewati entri ini saja
        return None
    if not host or "." not in host or any(ch.isspace() for ch in host):
        return None
    return host


def expand_domains(raw_sites: list[str]) -> list[str]:
    """Normalisasi domain dan tambahkan pasangan www./tanpa www. untuk domain utama."""
    result: set[str] = set()
    for item in raw_sites:
        domain = normalize_domain(str(item))
        if not domain:
            continue
        result.add(domain)
        if domain.startswith("www."):
            bare = domain[4:]
            if "." in bare:
                result.add(bare)  # www.instagram.com -> instagram.com juga diblokir
        elif len(domain.split(".")) == 2:
            result.add(f"www.{domain}")
    return sorted(result)


def load_blocked_sites(config_path: Path) -> list[str]:
    if not config_path.exists():
        print(f"[warn] Config tidak ditemukan: {config_path}", file=sys.stderr)
        return []
    try:
        data = json.loads(config_path.read_text(encoding="utf-8-sig"))
    except (json.JSONDecodeError, OSError) as exc:
        print(f"[warn] Gagal membaca config ({config_path}): {exc}", file=sys.stderr)
        return []
    if not isinstance(data, dict):
        return []
    blocklist = data.get("blocklist") or {}
    sites = blocklist.get("sites") if isinstance(blocklist, dict) else []
    if not isinstance(sites, list):
        print("[warn] blocklist.sites bukan berupa list.", file=sys.stderr)
        return []
    return expand_domains(sites)


def read_timer_state(state_path: Path) -> dict:
    """Baca state.json; default ke idle jika file belum ada atau rusak."""
    if not state_path.exists():
        return {"state": "idle"}
    try:
        data = json.loads(state_path.read_text(encoding="utf-8-sig"))
    except (json.JSONDecodeError, OSError) as exc:
        print(f"[warn] Gagal membaca state ({state_path}): {exc}", file=sys.stderr)
        return {"state": "idle"}
    if not isinstance(data, dict):
        return {"state": "idle"}
    return data


def parse_updated_at(raw: object) -> datetime | None:
    if not isinstance(raw, str) or not raw.strip():
        return None
    text = raw.strip()
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    try:
        return datetime.fromisoformat(text)
    except ValueError:
        return None


def get_state_age_sec(state_data: dict, now: datetime | None = None) -> float | None:
    dt = parse_updated_at(state_data.get("updated_at"))
    if dt is None:
        return None
    if dt.tzinfo is not None:
        ref = now if (now is not None and now.tzinfo is not None) else datetime.now(timezone.utc)
        return (ref - dt.astimezone(ref.tzinfo)).total_seconds()
    ref = now if (now is not None and now.tzinfo is None) else datetime.now()
    return (ref - dt).total_seconds()


def is_state_fresh(
    state_data: dict,
    max_age_sec: float = MAX_STATE_AGE_SEC,
    now: datetime | None = None,
) -> bool:
    age = get_state_age_sec(state_data, now=now)
    return age is not None and age <= max_age_sec


def should_block(state_data: dict, now: datetime | None = None) -> bool:
    """Blokir hanya aktif jika state == 'focus' dan updated_at <= 15 detik."""
    return state_data.get("state") == "focus" and is_state_fresh(state_data, now=now)


def strip_managed_block(content: str) -> str:
    """Hapus blok TOUCHGRASS lama tanpa merusak entri lain di file hosts."""
    lines = content.splitlines()
    cleaned: list[str] = []
    inside = False
    for line in lines:
        stripped = line.strip()
        if stripped == MARKER_START:
            inside = True
            continue
        if stripped == MARKER_END:
            inside = False
            continue
        if not inside:
            cleaned.append(line)
    while cleaned and cleaned[-1] == "":
        cleaned.pop()
    return "\n".join(cleaned) + ("\n" if cleaned else "")


def render_managed_block(domains: list[str]) -> str:
    if not domains:
        return ""
    lines = [MARKER_START]
    for domain in domains:
        lines.append(f"{BLOCK_IP_V4} {domain}")
        lines.append(f"{BLOCK_IP_V6} {domain}")
    lines.append(MARKER_END)
    return "\n".join(lines) + "\n"


def is_block_active(hosts_path: Path) -> bool:
    if not hosts_path.exists():
        return False
    content = hosts_path.read_text(encoding="utf-8", errors="replace")
    return MARKER_START in content and MARKER_END in content


def write_hosts(hosts_path: Path, enable: bool, domains: list[str]) -> bool:
    """Perbarui file hosts hanya jika ada perubahan. Return True jika file ditulis."""
    old_content = (
        hosts_path.read_text(encoding="utf-8", errors="replace")
        if hosts_path.exists()
        else ""
    )
    base = strip_managed_block(old_content)
    if enable and domains:
        separator = "\n" if base else ""
        new_content = f"{base}{separator}{render_managed_block(domains)}"
    else:
        new_content = base

    if new_content == old_content:
        return False

    # Tulis ke file sementara lalu ganti sekaligus, supaya /etc/hosts tidak pernah
    # setengah tertulis kalau proses mati atau listrik padam di tengah jalan.
    hosts_path.parent.mkdir(parents=True, exist_ok=True)
    mode = hosts_path.stat().st_mode & 0o777 if hosts_path.exists() else 0o644
    tmp = hosts_path.with_name(hosts_path.name + ".touchgrass.tmp")
    with tmp.open("w", encoding="utf-8", newline="\n") as fh:
        fh.write(new_content)
        fh.flush()
        os.fsync(fh.fileno())
    os.chmod(tmp, mode)
    os.replace(tmp, hosts_path)
    return True


def cmd_sync() -> None:
    config_path = get_config_path()
    state_path = get_state_path()
    hosts_path = get_hosts_path()

    state_data = read_timer_state(state_path)
    state_name = state_data.get("state", "idle")
    age = get_state_age_sec(state_data)
    fresh = age is not None and age <= MAX_STATE_AGE_SEC
    active = state_name == "focus" and fresh

    sites = load_blocked_sites(config_path) if active else []
    changed = write_hosts(hosts_path, active, sites)

    reason = ""
    if state_name == "focus" and not fresh:
        reason = f" (basi: {age:.1f}s lalu)" if age is not None else " (updated_at kosong/tidak valid)"

    label = "AKTIF" if (active and sites) else "NONAKTIF"
    suffix = " (diperbarui)" if changed else " (tidak ada perubahan)"
    print(f"state={state_name}{reason} -> blokir {label}{suffix}")


def cmd_enable() -> None:
    sites = load_blocked_sites(get_config_path())
    changed = write_hosts(get_hosts_path(), True, sites)
    print(f"Blokir diaktifkan untuk {len(sites)} domain." if changed else "Blokir sudah aktif dan terbaru.")


def cmd_disable() -> None:
    changed = write_hosts(get_hosts_path(), False, [])
    print("Blokir dinonaktifkan." if changed else "Blokir sudah nonaktif.")


def cmd_status() -> None:
    config_path = get_config_path()
    state_path = get_state_path()
    hosts_path = get_hosts_path()

    state_data = read_timer_state(state_path)
    age = get_state_age_sec(state_data)
    fresh = age is not None and age <= MAX_STATE_AGE_SEC
    sites = load_blocked_sites(config_path)
    info = {
        "timer_state": state_data.get("state", "idle"),
        "state_updated_at": state_data.get("updated_at"),
        "state_age_sec": round(age, 2) if age is not None else None,
        "state_fresh": fresh,
        "should_block": state_data.get("state") == "focus" and fresh,
        "hosts_block_active": is_block_active(hosts_path),
        "domain_count": len(sites),
        "config_path": str(config_path),
        "state_path": str(state_path),
        "hosts_path": str(hosts_path),
    }
    print(json.dumps(info, indent=2))


def cmd_watch(interval: float) -> None:
    print(f"Memantau {get_state_path()} setiap {interval} detik (Ctrl+C untuk berhenti)...")
    try:
        while True:
            try:
                cmd_sync()
            except Exception as exc:
                print(f"[error] Gagal sinkronisasi: {exc}", file=sys.stderr)
            time.sleep(interval)
    except KeyboardInterrupt:
        print("\nDihentikan.")


def main() -> int:
    parser = argparse.ArgumentParser(description="TouchGrass OS Website Blocker")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("sync", help="Sinkronkan file hosts dengan status Pomodoro saat ini")
    sub.add_parser("enable", help="Paksa aktifkan blokir dari config.json")
    sub.add_parser("disable", help="Paksa nonaktifkan blokir")
    sub.add_parser("status", help="Tampilkan status timer dan file hosts")
    watch_parser = sub.add_parser("watch", help="Pantau state.json terus-menerus (untuk daemon)")
    watch_parser.add_argument("--interval", type=float, default=1.0)

    args = parser.parse_args()
    try:
        if args.command == "sync":
            cmd_sync()
        elif args.command == "enable":
            cmd_enable()
        elif args.command == "disable":
            cmd_disable()
        elif args.command == "status":
            cmd_status()
        elif args.command == "watch":
            cmd_watch(max(0.2, args.interval))
    except PermissionError as exc:
        print(f"[error] Tidak punya izin menulis ke file hosts (jalankan sebagai root/daemon): {exc}", file=sys.stderr)
        return 1
    except RuntimeError as exc:
        print(f"[error] {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
