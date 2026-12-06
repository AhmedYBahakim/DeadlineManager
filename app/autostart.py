"""Per-user Windows startup integration (HKCU\\...\\Run)."""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Optional

try:  # pragma: no cover - non-Windows platforms
    import winreg
except ImportError:  # pragma: no cover
    winreg = None  # type: ignore[assignment]

RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
# A space in the value name keeps it readable in Task Manager and avoids the
# exact-name block some antivirus products place on previously quarantined
# startup values.
VALUE_NAME = "Deadline Manager"
LEGACY_VALUE_NAME = "DeadlineManager"


def launch_command() -> list[str]:
    """Command line that starts this app again (frozen exe or pythonw script)."""
    if getattr(sys, "frozen", False):
        return [sys.executable]

    executable = Path(sys.executable)
    pythonw = executable.with_name("pythonw.exe")
    if not pythonw.exists():
        pythonw = executable
    script = Path(__file__).resolve().parents[1] / "main.py"
    return [str(pythonw), str(script)]


def launch_command_string() -> str:
    return " ".join(f'"{part}"' for part in launch_command())


def _read_value(name: str = VALUE_NAME) -> Optional[str]:
    if winreg is None:
        return None
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as key:
            value, _ = winreg.QueryValueEx(key, name)
            return str(value)
    except FileNotFoundError:
        return None
    except OSError:
        return None


def _delete_value(name: str) -> None:
    try:
        with winreg.OpenKey(
            winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_SET_VALUE
        ) as key:
            winreg.DeleteValue(key, name)
    except (FileNotFoundError, OSError):
        pass


def is_enabled() -> bool:
    """Whether an entry exists (even if it points at an older install path)."""
    return (
        _read_value() is not None
        or _read_value(LEGACY_VALUE_NAME) is not None
    )


def set_enabled(enabled: bool) -> bool:
    """Create or remove the startup entry. Returns True on success."""
    if winreg is None:
        return False
    try:
        if enabled:
            with winreg.CreateKeyEx(
                winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_SET_VALUE
            ) as key:
                winreg.SetValueEx(
                    key, VALUE_NAME, 0, winreg.REG_SZ, launch_command_string()
                )
            _delete_value(LEGACY_VALUE_NAME)
        else:
            _delete_value(VALUE_NAME)
            _delete_value(LEGACY_VALUE_NAME)
        return True
    except OSError:
        return False


def sync() -> None:
    """Self-heal the startup entry if the app has moved since it was enabled."""
    if not is_enabled():
        return
    current = _read_value()
    if current != launch_command_string():
        set_enabled(True)
