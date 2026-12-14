"""Global push-to-talk hotkey (optional alternative to the wake word).

Uses the `keyboard` package on Windows (works out of the box; on Linux
it needs root, which is fine -- Windows is the current target). Degrades
gracefully: if `keyboard` isn't installed, start() logs a warning and
returns False, and the always-on wake-word voice loop keeps working.
"""
from core.logging_utils import add_log

try:
    import keyboard
except ImportError:
    keyboard = None


class GlobalHotkey:
    def __init__(self, combo: str, callback):
        self.combo = combo
        self.callback = callback
        self.registered = False

    def start(self) -> bool:
        if keyboard is None:
            add_log("hotkey", "keyboard package not installed; push-to-talk disabled.")
            return False
        try:
            keyboard.add_hotkey(self.combo, self._fire, suppress=False)
            self.registered = True
            return True
        except Exception as e:
            add_log("hotkey", f"could not register hotkey '{self.combo}': {e}")
            return False

    def _fire(self):
        try:
            self.callback()
        except Exception as e:
            add_log("hotkey", f"hotkey callback failed: {e}")

    def stop(self):
        if keyboard is not None and self.registered:
            try:
                keyboard.remove_hotkey(self.combo)
            except Exception:
                pass
            self.registered = False
