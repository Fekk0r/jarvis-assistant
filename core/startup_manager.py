"""Registers / unregisters Jarvis to launch automatically when Windows
starts, by placing a shortcut in the current user's Startup folder.
No admin rights needed, and easy to remove by hand too: just delete
the shortcut from shell:startup.
"""
from pathlib import Path

from core.logging_utils import add_log

try:
    import winshell
    from win32com.client import Dispatch
except ImportError:
    winshell = None
    Dispatch = None


def _shortcut_path():
    if winshell is None:
        return None
    return Path(winshell.startup()) / "Jarvis Assistant.lnk"


def is_enabled() -> bool:
    path = _shortcut_path()
    return bool(path and path.exists())


def enable(target_script: Path, python_exe: str = "pythonw.exe") -> bool:
    """python_exe defaults to pythonw.exe (no console window). Pass the
    full path to your venv's pythonw.exe so the shortcut doesn't depend
    on PATH at boot time."""
    if winshell is None or Dispatch is None:
        add_log("startup", "pywin32/winshell not installed; can't manage startup.")
        return False

    path = _shortcut_path()
    shell = Dispatch("WScript.Shell")
    shortcut = shell.CreateShortCut(str(path))
    shortcut.Targetpath = python_exe
    shortcut.Arguments = f'"{target_script}"'
    shortcut.WorkingDirectory = str(target_script.parent)
    shortcut.IconLocation = python_exe
    shortcut.save()
    add_log("startup", f"Startup shortcut created at {path}")
    return True


def disable() -> bool:
    path = _shortcut_path()
    if path and path.exists():
        path.unlink()
        add_log("startup", "Startup shortcut removed.")
        return True
    return False
