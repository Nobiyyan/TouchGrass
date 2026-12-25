"""Aturan isi pengaturan (murni logika, tanpa GTK dan tanpa menulis file).

Dipakai dua kali: oleh GUI supaya kesalahan langsung kelihatan, dan oleh save.py
(root) yang memeriksa ulang semuanya sebelum menulis config.json.

Bentuk perubahan (patch) yang boleh dikirim GUI:
{"timer": {...}, "blocklist": {"apps": [...], "sites": [...]},
 "exam": {"allow_apps": [...], "allow_sites": [...], "duration_min": 60}}
Bagian lain di config.json (hash kode, autostart, dst.) tidak pernah disentuh.
"""

from __future__ import annotations

import copy
import re
from urllib.parse import urlsplit

# nama -> (minimal, maksimal, bawaan)
TIMER_LIMITS = {
    "focus_min": (1, 180, 25),
    "short_break_min": (1, 60, 5),
    "long_break_min": (1, 120, 15),
    "rounds": (1, 12, 4),
}
EXAM_DURATION = (1, 1440, 60)  # batas yang sama dengan exam-mode
MAX_ITEMS = 500
MAX_AUTOSTART_APPS = 5

_LABEL = re.compile(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?")
_APP = re.compile(r"[A-Za-z0-9][A-Za-z0-9._+-]{0,99}")


class SettingsError(Exception):
    """Kesalahan yang pesannya boleh langsung ditampilkan ke pengguna."""


# ---------- pemeriksa nilai ----------
def clean_site(value) -> str:
    """'https://www.YouTube.com/watch' -> 'www.youtube.com'. Selain nama domain ditolak."""
    if not isinstance(value, str) or not value.strip():
        raise SettingsError("Alamat situs masih kosong.")
    text = value.strip()
    try:
        host = urlsplit(text if "://" in text else "//" + text).hostname or ""
        host = host.rstrip(".").encode("idna").decode("ascii").lower()
    except ValueError:  # termasuk UnicodeError
        host = ""
    labels = host.split(".")
    if len(host) > 253 or len(labels) < 2 or not all(_LABEL.fullmatch(p) for p in labels) or labels[-1].isdigit():
        raise SettingsError(f'"{text[:60]}" bukan alamat situs. Contoh yang benar: youtube.com')
    return host


def clean_app(value) -> str:
    """Nama program seperti di menu aplikasi, mis. 'firefox'."""
    if not isinstance(value, str) or not _APP.fullmatch(value.strip()):
        raise SettingsError("Nama aplikasi tidak valid.")
    return value.strip()


def _clean_list(value, cleaner, name: str) -> list[str]:
    if not isinstance(value, list):
        raise SettingsError(f"{name} harus berupa daftar.")
    if len(value) > MAX_ITEMS:
        raise SettingsError(f"{name} terlalu banyak (maksimal {MAX_ITEMS}).")
    return list(dict.fromkeys(cleaner(v) for v in value))  # buang yang dobel, urutan tetap


def _clean_int(value, limits, name: str) -> int:
    low, high, _default = limits
    if type(value) is not int or not low <= value <= high:  # type() menolak True/False
        raise SettingsError(f"{name} harus angka {low} sampai {high}.")
    return value


def clean_patch(patch) -> dict:
    """Periksa patch. Kunci yang tidak dikenal ditolak, bukan diabaikan diam-diam."""
    if not isinstance(patch, dict):
        raise SettingsError("Format perubahan tidak valid.")
    result: dict = {}
    for section, values in patch.items():
        if section not in ("timer", "blocklist", "exam", "autostart") or not isinstance(values, dict):
            raise SettingsError(f"Bagian {section!r} tidak boleh diubah dari Pengaturan.")
        out = result.setdefault(section, {})
        for key, value in values.items():
            if section == "timer" and key in TIMER_LIMITS:
                out[key] = _clean_int(value, TIMER_LIMITS[key], key)
            elif section == "timer" and key == "break_screen":
                if type(value) is not bool:
                    raise SettingsError("break_screen harus true atau false.")
                out[key] = value
            elif section == "exam" and key == "duration_min":
                out[key] = _clean_int(value, EXAM_DURATION, "Durasi ujian")
            elif (section, key) in (("blocklist", "sites"), ("exam", "allow_sites")):
                out[key] = _clean_list(value, clean_site, "Daftar situs")
            elif (section, key) in (("blocklist", "apps"), ("exam", "allow_apps")):
                out[key] = _clean_list(value, clean_app, "Daftar aplikasi")
            elif section == "autostart" and key == "apps":
                apps = _clean_list(value, clean_app, "Daftar autostart")

                if len(apps) > MAX_AUTOSTART_APPS:
                    raise SettingsError(
                        f"Autostart maksimal {MAX_AUTOSTART_APPS} aplikasi."
                    )

                out[key] = apps
            else:
                raise SettingsError(f"{section}.{key} tidak boleh diubah dari Pengaturan.")
    return result


# ---------- baca, bandingkan, gabungkan ----------
def _section(raw: dict, name: str) -> dict:
    value = raw.get(name)
    return value if isinstance(value, dict) else {}


def _valid_items(value, cleaner) -> list[str]:
    """Untuk ditampilkan: item yang tidak valid di file dilewati, bukan bikin GUI gagal terbuka."""
    items = []
    for v in value if isinstance(value, list) else []:
        try:
            items.append(cleaner(v))
        except SettingsError:
            continue
    return list(dict.fromkeys(items))


def current_values(raw) -> dict:
    """Isi config.json -> nilai yang ditampilkan GUI. Yang hilang/rusak diganti bawaan."""
    raw = raw if isinstance(raw, dict) else {}
    timer, block, exam = _section(raw, "timer"), _section(raw, "blocklist"), _section(raw, "exam")
    autostart = _section(raw, "autostart")

    def number(section, key, limits):
        v = section.get(key)
        return v if type(v) is int and limits[0] <= v <= limits[1] else limits[2]

    return {
        "timer": {
            **{k: number(timer, k, lim) for k, lim in TIMER_LIMITS.items()},
            "break_screen": timer.get("break_screen") is not False
        },
        "blocklist": {
            "apps": _valid_items(block.get("apps"), clean_app),
            "sites": _valid_items(block.get("sites"), clean_site)
        },
        "exam": {
            "allow_apps": _valid_items(exam.get("allow_apps"), clean_app),
            "allow_sites": _valid_items(exam.get("allow_sites"), clean_site),
            "duration_min": number(exam, "duration_min", EXAM_DURATION)
        },
        "autostart": {
            "apps": _valid_items(
                autostart.get("apps"), clean_app
            )[:MAX_AUTOSTART_APPS]
        },
    }


def _same(a, b) -> bool:
    """Urutan di dalam daftar tidak berarti apa-apa: centang lalu lepas = tidak berubah."""
    if isinstance(a, list) and isinstance(b, list):
        return sorted(a) == sorted(b)
    return a == b


def diff(old: dict, new: dict) -> dict:
    """Hanya nilai yang berubah, dalam bentuk patch. {} kalau tidak ada perubahan."""
    patch: dict = {}
    for section, values in new.items():
        for key, value in values.items():
            if not _same(old.get(section, {}).get(key), value):
                patch.setdefault(section, {})[key] = value
    return patch


def apply_patch(raw: dict, patch: dict) -> dict:
    """Config baru = config lama + patch. Bagian lain dan kunci lain dipertahankan."""
    result = copy.deepcopy(raw)
    for section, values in clean_patch(patch).items():
        if not isinstance(result.get(section), dict):
            result[section] = {}
        result[section].update(values)
    return result


class Draft:
    """Perubahan yang belum disimpan: nilai tersimpan + nilai yang sedang diedit di GUI."""

    def __init__(self, raw):
        self.saved = current_values(raw)
        self.values = copy.deepcopy(self.saved)

    @property
    def patch(self) -> dict:
        return diff(self.saved, self.values)

    def add_site(self, section: str, key: str, text: str) -> str:
        site = clean_site(text)
        items = self.values[section][key]
        if site in items:
            raise SettingsError(f"{site} sudah ada di daftar.")
        if len(items) >= MAX_ITEMS:
            raise SettingsError(f"Daftar sudah penuh (maksimal {MAX_ITEMS}).")
        items.append(site)
        return site

    def set_item(self, section: str, key: str, item: str, present: bool) -> None:
        items = self.values[section][key]

        is_autostart = section == "autostart" and key == "apps"

        if is_autostart:
            item = clean_app(item)

        if present and item not in items:
            if is_autostart and len(items) >= MAX_AUTOSTART_APPS:
                raise SettingsError(
                    f"Autostart maksimal {MAX_AUTOSTART_APPS} aplikasi."
                )

            items.append(item)

        elif not present and item in items:
            items.remove(item)