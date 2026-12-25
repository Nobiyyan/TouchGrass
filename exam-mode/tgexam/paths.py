"""Lokasi kontrak; TOUCHGRASS_EXAM adalah override lokal untuk pengembangan."""
import os
from pathlib import Path


def config_path() -> Path:
    return Path(os.environ.get("TOUCHGRASS_CONFIG", "/etc/touchgrass/config.json"))


def exam_path() -> Path:
    return Path(os.environ.get("TOUCHGRASS_EXAM", "/var/lib/touchgrass/exam.json"))
