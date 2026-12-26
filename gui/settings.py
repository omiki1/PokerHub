"""Small QSettings factory that keeps automated tests off the real preference store."""

from __future__ import annotations

import os
from pathlib import Path

from PySide6.QtCore import QSettings


def settings_store() -> QSettings:
    """Production uses native preferences; tests can point at a throwaway INI file."""
    override = os.environ.get("POKERHUB_SETTINGS_FILE", "")
    if override:
        path = Path(override)
        path.parent.mkdir(parents=True, exist_ok=True)
        return QSettings(str(path), QSettings.Format.IniFormat)
    return QSettings("PokerHub", "PokerHub")
