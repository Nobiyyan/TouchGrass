"""Penyimpan pengaturan. Dijalankan sebagai root lewat pkexec oleh GUI.

Membaca satu objek JSON dari stdin:
    {"patch": {...}, "supervisor_code": "..."}
lalu memeriksa ulang semua nilai dan menulis /etc/touchgrass/config.json secara atomik.
GUI tidak dipercaya: apa pun yang tidak lolos model.clean_patch() ditolak.

Kode keluar: 0 berhasil, 1 ditolak (alasan di stderr, satu baris).
"""

from __future__ import annotations

import fcntl
import json
import os
import stat
import sys
import tempfile
import time
from contextlib import contextmanager
from pathlib import Path

from .model import SettingsError, apply_patch, clean_patch, current_values, diff
from .passwords import authorize_password

MAX_INPUT = 1_000_000
# settings/ dan exam-mode/ bersebelahan, baik di repo maupun di /opt/touchgrass.
EXAM_MODE_DIR = Path(__file__).resolve().parents[2] / "exam-mode"


def config_path() -> Path:
    return Path(os.environ.get("TOUCHGRASS_CONFIG", "/etc/touchgrass/config.json"))


def exam_path() -> Path:
    return Path(os.environ.get("TOUCHGRASS_EXAM", "/var/lib/touchgrass/exam.json"))


@contextmanager
def _locked(path: Path):
    """File kunci yang sama dengan exam-mode (tgexam/storage.py)."""
    with path.with_name(path.name + ".lock").open("a", encoding="utf-8") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        yield


def _read_config(path: Path) -> dict:
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise SettingsError(f"config.json tidak bisa dibaca: {exc}") from exc
    if not isinstance(raw, dict):
        raise SettingsError("config.json bukan objek JSON.")
    return raw


def _write_config(path: Path, data: dict) -> None:
    before = path.stat()
    fd, name = tempfile.mkstemp(prefix=f".{path.name}.", suffix=".tmp", dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as file:
            json.dump(data, file, indent=2, ensure_ascii=False)
            file.write("\n")
            file.flush()
            os.fsync(file.fileno())
        os.chmod(name, stat.S_IMODE(before.st_mode))
        os.replace(name, path)
    except BaseException:
        Path(name).unlink(missing_ok=True)
        raise


def exam_running(path: Path, now: float) -> bool:
    """Status ujian yang tidak terbaca dianggap sedang ujian (lebih aman menolak)."""
    try:
        state = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return False
    except (OSError, ValueError):
        return True
    if not isinstance(state, dict):
        return True
    if not state.get("active"):
        return False
    ends_at = state.get("ends_at")
    return not isinstance(ends_at, (int, float)) or now < ends_at


def _check_exam_allowed(raw: dict, code, now: float) -> None:
    if exam_running(exam_path(), now):
        raise SettingsError("Ujian sedang berlangsung. Pengaturan ujian tidak bisa diubah.")
    exam = raw.get("exam")
    encoded = exam.get("supervisor_hash") if isinstance(exam, dict) else ""
    if not encoded:
        return
    sys.path.insert(0, str(EXAM_MODE_DIR))
    try:
        from tgexam.security import verify
    except ImportError as exc:
        raise SettingsError("Modul Mode Ujian tidak ditemukan, kode pengawas tidak bisa diperiksa.") from exc
    if not isinstance(code, str) or not verify(code, encoded):
        raise SettingsError("Kode pengawas salah.")


def save(request, now: float | None = None) -> bool:
    """Return True kalau file konfigurasi berubah."""

    if not isinstance(request, dict):
        raise SettingsError("Format permintaan tidak valid.")

    patch = clean_patch(request.get("patch"))

    path = config_path()
    now = time.time() if now is None else now

    with _locked(path):
        raw = _read_config(path)

        # Verifikasi password pengaturan.
        new_hash = authorize_password(
            raw,
            request.get("settings_password", ""),
            request.get("new_password")
        )

        # Penggantian password tidak boleh dilakukan saat ujian.
        if new_hash is not None and exam_running(exam_path(), now):
            raise SettingsError(
                "Password tidak bisa diubah saat ujian berlangsung."
            )

        # Pertahankan otorisasi khusus Mode Ujian.
        if "exam" in diff(
            current_values(raw),
            {"exam": patch.get("exam", {})}
        ):
            _check_exam_allowed(
                raw,
                request.get("supervisor_code"),
                now
            )

        new = apply_patch(raw, patch)

        # Hash dibuat oleh backend, bukan diterima langsung dari GUI.
        if new_hash is not None:
            new.setdefault("security", {})
            new["security"]["settings_password_hash"] = new_hash

        if new == raw:
            return False

        _write_config(path, new)

        return True


def main() -> int:
    try:
        text = sys.stdin.read(MAX_INPUT + 1)
        if len(text) > MAX_INPUT:
            raise SettingsError("Permintaan terlalu besar.")
        try:
            request = json.loads(text)
        except ValueError as exc:
            raise SettingsError("Permintaan bukan JSON yang valid.") from exc
        save(request)
    except SettingsError as exc:
        print(exc, file=sys.stderr)
        return 1
    except OSError as exc:
        print(f"Gagal menyimpan: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
