"""Deadline Manager application package."""

from __future__ import annotations

import sys
from pathlib import Path

APP_NAME = "Deadline Manager"
APP_ID = "DeadlineManager.App"
VERSION = "1.0.0"


def asset_path(name: str) -> Path:
    """Return the absolute path of a bundled asset, supporting PyInstaller builds."""
    if getattr(sys, "frozen", False):
        base = Path(getattr(sys, "_MEIPASS", Path(sys.executable).parent))
    else:
        base = Path(__file__).resolve().parent.parent
    return base / "assets" / name
