"""Menulis status timer ke state.json (dibaca app-blocker dan web-blocker)."""

from __future__ import annotations

import json
import logging
import os
from datetime import datetime
from pathlib import Path

from . import paths

log = logging.getLogger(__name__)


class StateWriter:
    """Tulis atomik (file temp + rename) supaya pembaca tidak pernah dapat JSON setengah jadi.

    Isi file persis sesuai kontrak:
    {"state", "remaining_sec", "round", "updated_at"}
    """

    def __init__(self, path: str | Path | None = None):
        self._path = Path(path) if path else paths.state_path()
        self._warned = False

    @property
    def path(self) -> Path:
        return self._path

    def write(self, snapshot) -> bool:
        data = {
            "state": snapshot.state,
            "remaining_sec": snapshot.remaining_sec,
            "round": snapshot.round,
            "updated_at": datetime.now().isoformat(timespec="seconds"),
        }
        tmp = self._path.with_name(self._path.name + ".tmp")
        try:
            self._path.parent.mkdir(parents=True, exist_ok=True)
            tmp.write_text(json.dumps(data), encoding="utf-8")
            os.replace(tmp, self._path)
        except OSError as e:
            if not self._warned:
                log.warning(
                    "Gagal menulis status timer ke %s (%s). "
                    "Untuk dev, set env TOUCHGRASS_STATE ke path yang bisa ditulis.",
                    self._path, e,
                )
                self._warned = True
            return False
        self._warned = False
        return True
