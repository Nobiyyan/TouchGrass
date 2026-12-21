"""Hanya mengelola exam dan security.emergency_hash; section lain dipertahankan."""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import urlsplit

from .paths import config_path
from .security import make_hash, valid_hash, verify
from .storage import ExamError, exclusive_lock, read_object, write_object

MAX_DURATION_MIN = 1440  # batas lokal yang diusulkan (24 jam)
_LABEL = re.compile(r"^[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?$")


def domain(value: str, *, url: bool = False) -> str:
    """Daftar berisi hostname tepat (tanpa wildcard); masukan kueri boleh URL."""
    try:
        value = value.strip()
        if not value or not isinstance(value, str):
            raise ValueError
        if url:
            parsed = urlsplit(value if "://" in value else "//" + value)
            if parsed.scheme not in ("", "http", "https") or not parsed.hostname:
                raise ValueError
            value = parsed.hostname
        normalized = value.rstrip(".").encode("idna").decode("ascii").lower()
        if len(normalized) > 253 or not all(_LABEL.fullmatch(label) for label in normalized.split(".")):
            raise ValueError
        return normalized
    except (AttributeError, UnicodeError, ValueError) as exc:
        raise ExamError(f"Hostname tidak valid: {value!r}") from exc


def string_list(value, name: str) -> tuple[str, ...]:
    if not isinstance(value, (list, tuple)) or any(
        not isinstance(item, str) or not item.strip() for item in value
    ):
        raise ExamError(f"{name} harus berisi daftar string tidak kosong.")
    return tuple(dict.fromkeys(item.strip() for item in value))


def site_list(value) -> tuple[str, ...]:
    return tuple(dict.fromkeys(domain(item) for item in string_list(value, "exam.allow_sites")))


def duration(value) -> int:
    if type(value) is not int or not 1 <= value <= MAX_DURATION_MIN:
        raise ExamError(f"exam.duration_min harus bilangan bulat 1–{MAX_DURATION_MIN}.")
    return value


@dataclass(frozen=True)
class ExamConfig:
    duration_min: int
    allow_apps: tuple[str, ...]
    allow_sites: tuple[str, ...]
    supervisor_hash: str = field(repr=False)
    emergency_hash: str = field(repr=False)

    @property
    def codes_ready(self) -> bool:
        return valid_hash(self.supervisor_hash) and valid_hash(self.emergency_hash)


def _section(data: dict, key: str) -> dict:
    value = data.get(key, {})
    if not isinstance(value, dict):
        raise ExamError(f"Section {key} harus berupa objek JSON.")
    return value


def _hashes(data: dict) -> tuple[str, str]:
    exam, security = _section(data, "exam"), _section(data, "security")
    supervisor, emergency = exam.get("supervisor_hash", ""), security.get("emergency_hash", "")
    if not isinstance(supervisor, str) or not isinstance(emergency, str):
        raise ExamError("Hash kode harus berupa string.")
    return supervisor, emergency


def load_hashes(path: Path) -> tuple[str, str]:
    # Jalur keluar tidak bergantung pada validitas durasi/allowlist yang
    # mungkin terubah dari Settings. JSON dan hash tetap harus valid.
    return _hashes(read_object(path))


def from_object(data: dict) -> ExamConfig:
    exam = _section(data, "exam")
    supervisor, emergency = _hashes(data)
    return ExamConfig(
        duration(exam.get("duration_min", 60)),
        string_list(exam.get("allow_apps", []), "exam.allow_apps"),
        site_list(exam.get("allow_sites", [])),
        supervisor, emergency,
    )


def load(path: Path | None = None) -> ExamConfig:
    return from_object(read_object(path or config_path()))


def check_supervisor_hash(encoded: str, code: str) -> None:
    if not verify(code, encoded):
        raise ExamError("Kode pengawas salah atau belum dikonfigurasi.")


def check_supervisor(config: ExamConfig, code: str) -> None:
    check_supervisor_hash(config.supervisor_hash, code)


def configure(path: Path, *, minutes=None, apps=None, sites=None, supervisor_code="") -> ExamConfig:
    """Baca-modifikasi-tulis, tidak mengganti section milik modul lain."""
    with exclusive_lock(path):
        raw = read_object(path)
        cfg = from_object(raw)
        if cfg.supervisor_hash:
            check_supervisor(cfg, supervisor_code)
        raw.setdefault("exam", {})
        if minutes is not None:
            raw["exam"]["duration_min"] = duration(minutes)
        if apps is not None:
            raw["exam"]["allow_apps"] = list(string_list(apps, "exam.allow_apps"))
        if sites is not None:
            raw["exam"]["allow_sites"] = list(site_list(sites))
        new = from_object(raw)
        write_object(path, raw)
        return new


def set_codes(path: Path, supervisor: str, emergency: str, *, old_supervisor="") -> None:
    if supervisor == emergency:
        raise ExamError("Kode pengawas dan kode darurat harus berbeda.")
    with exclusive_lock(path):
        raw = read_object(path)
        cfg = from_object(raw)
        if cfg.supervisor_hash:
            check_supervisor(cfg, old_supervisor)
        supervisor_hash = make_hash(supervisor)
        emergency_hash = make_hash(emergency)
        raw.setdefault("exam", {})["supervisor_hash"] = supervisor_hash
        raw.setdefault("security", {})["emergency_hash"] = emergency_hash
        write_object(path, raw)
