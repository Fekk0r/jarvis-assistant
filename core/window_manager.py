"""Windows window management: minimize / maximize / close / focus / snap.
Requires pywin32 (`pip install pywin32`). Windows only.
"""
from core.logging_utils import add_log

try:
    import win32gui
    import win32con
    import win32api
except ImportError:
    win32gui = None
    win32con = None
    win32api = None


def _require_win32():
    if win32gui is None:
        raise RuntimeError("pywin32 not installed: pip install pywin32")


def list_windows():
    _require_win32()
    windows = []

    def _enum(hwnd, _):
        if win32gui.IsWindowVisible(hwnd) and win32gui.GetWindowText(hwnd):
            windows.append((hwnd, win32gui.GetWindowText(hwnd)))

    win32gui.EnumWindows(_enum, None)
    return windows


def _find_window(target: str):
    target = target.lower().strip()
    matches = [(hwnd, title) for hwnd, title in list_windows() if target in title.lower()]
    return matches[0] if matches else None


def _work_area(hwnd=None):
    # Work area excludes the taskbar. Uses the TARGET window's monitor
    # (not just whichever window currently has focus) so snapping is
    # correct on multi-monitor setups.
    try:
        monitor = win32api.MonitorFromWindow(hwnd or win32gui.GetForegroundWindow())
        info = win32api.GetMonitorInfo(monitor)
        return info["Work"]  # (left, top, right, bottom)
    except Exception:
        return (0, 0, win32api.GetSystemMetrics(0), win32api.GetSystemMetrics(1))


def act_on_window(action: str, target: str):
    _require_win32()
    found = _find_window(target)
    if not found:
        return {"success": False, "message": f"No open window matching '{target}'."}

    hwnd, title = found

    if action == "minimize":
        win32gui.ShowWindow(hwnd, win32con.SW_MINIMIZE)
    elif action == "maximize":
        win32gui.ShowWindow(hwnd, win32con.SW_MAXIMIZE)
    elif action == "close":
        win32gui.PostMessage(hwnd, win32con.WM_CLOSE, 0, 0)
    elif action == "focus":
        win32gui.ShowWindow(hwnd, win32con.SW_RESTORE)
        win32gui.SetForegroundWindow(hwnd)
    elif action in ("snap left", "snap right"):
        left, top, right, bottom = _work_area(hwnd)
        width = (right - left) // 2
        win32gui.ShowWindow(hwnd, win32con.SW_RESTORE)
        x = left if action == "snap left" else left + width
        win32gui.SetWindowPos(hwnd, 0, x, top, width, bottom - top, win32con.SWP_NOZORDER)
    else:
        return {"success": False, "message": f"Unknown window action '{action}'."}

    messages = {
        "minimize": f"Minimized {title}.",
        "maximize": f"Maximized {title}.",
        "close": f"Closed {title}.",
        "focus": f"Switched to {title}.",
        "snap left": f"Snapped {title} to the left.",
        "snap right": f"Snapped {title} to the right.",
    }
    add_log("window", f"{action} -> {title}")
    return {"success": True, "message": messages.get(action, f"Done: {title}.")}
