"""Lokasi file sesuai docs/kontrak.md. Bisa di-override env var untuk dev/tes."""

import os
from pathlib import Path

DEFAULT_CONFIG = "/etc/touchgrass/config.json"
DEFAULT_STATE = "/run/touchgrass/state.json"
# Lokasi stats ditetapkan di docs/kontrak.md (bagian Keputusan tim).
DEFAULT_STATS = "~/.local/share/touchgrass/stats.json"


def config_path() -> Path:
    return Path(os.environ.get("TOUCHGRASS_CONFIG", DEFAULT_CONFIG))


def state_path() -> Path:
    return Path(os.environ.get("TOUCHGRASS_STATE", DEFAULT_STATE))


def stats_path() -> Path:
    return Path(os.environ.get("TOUCHGRASS_STATS", DEFAULT_STATS)).expanduser()
