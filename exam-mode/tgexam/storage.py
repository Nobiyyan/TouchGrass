"""Penyimpanan JSON atomik dan penguncian proses pada Linux."""
from __future__ import annotations

import fcntl
import json
import os
import stat
import tempfile
from contextlib import contextmanager
from pathlib import Path


class ExamError(Exception):
    """Kesalahan yang dapat dilaporkan ke pengguna tanpa traceback."""


_MISSING = object()


def read_object(path: Path, *, missing=_MISSING):
    try:
        with path.open(encoding="utf-8") as file:
            data = json.load(file)
    except FileNotFoundError as exc:
        if missing is not _MISSING:
            return missing
        raise ExamError(f"File belum tersedia: {path}") from exc
    except (OSError, ValueError) as exc:
        raise ExamError(f"Gagal membaca JSON {path}: {exc}") from exc
    if not isinstance(data, dict):
        raise ExamError(f"Format JSON {path} harus berupa objek.")
    return data


@contextmanager
def exclusive_lock(path: Path):
    """Lock terpisah, tetap berlaku meskipun file JSON di-replace."""
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.with_name(path.name + ".lock").open("a", encoding="utf-8") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            try:
                yield
            finally:
                fcntl.flock(lock, fcntl.LOCK_UN)
    except OSError as exc:
        raise ExamError(f"Tidak dapat mengunci {path}: {exc}") from exc


def write_object(path: Path, data: dict, *, default_mode: int = 0o640) -> None:
    """Jangan pernah tinggalkan JSON setengah tertulis; pertahankan izin file."""
    temp = None
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        try:
            previous = path.stat()
        except FileNotFoundError:
            previous = None
        fd, name = tempfile.mkstemp(prefix=f".{path.name}.", suffix=".tmp", dir=path.parent)
        temp = Path(name)
        with os.fdopen(fd, "w", encoding="utf-8") as file:
            if previous is not None:
                current = os.fstat(file.fileno())
                if (current.st_uid, current.st_gid) != (previous.st_uid, previous.st_gid):
                    os.fchown(file.fileno(), previous.st_uid, previous.st_gid)
            os.fchmod(file.fileno(), stat.S_IMODE(previous.st_mode) if previous else default_mode)
            json.dump(data, file, indent=2, ensure_ascii=False)
            file.write("\n")
            file.flush()
            os.fsync(file.fileno())
        os.replace(temp, path)
        temp = None
        dir_fd = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(dir_fd)
        finally:
            os.close(dir_fd)
    except OSError as exc:
        raise ExamError(f"Gagal menyimpan {path}: {exc}") from exc
    finally:
        if temp is not None:
            temp.unlink(missing_ok=True)
