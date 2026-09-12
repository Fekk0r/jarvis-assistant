"""Timers & reminders: a background scheduler plus a natural-language
time parser.

Fully offline. Reminders are persisted in the memory DB (SQLite), and a
daemon thread fires them at their due time by calling `on_due(text)`.
The time parser (`parse_reminder`) is a pure function so it can be unit
tested without any dependencies.

Supported phrasing:
    "in 10 minutes"            "10 minutes"           "for 2 hours"
    "at 5pm"                   "at 17:30"             "tomorrow at 9am"
"""
import datetime
import re
import threading

from core.logging_utils import add_log

_TIME_UNITS = {
    "sec": 1, "secs": 1, "second": 1, "seconds": 1,
    "min": 60, "mins": 60, "minute": 60, "minutes": 60,
    "hour": 3600, "hours": 3600, "hr": 3600, "hrs": 3600,
}

_DURATION_RE = re.compile(
    r"\b(?:in|for)\s+(\d+)\s*(seconds?|secs?|minutes?|mins?|hours?|hrs?)\b", re.IGNORECASE
)
_BARE_DURATION_RE = re.compile(
    r"\b(\d+)\s*(seconds?|secs?|minutes?|mins?|hours?|hrs?)\b", re.IGNORECASE
)
_CLOCK_RE = re.compile(
    r"\b(tomorrow|today)?\s*(?:at\s+)?(\d{1,2})(?::(\d{2}))?\s*(am|pm)?\b", re.IGNORECASE
)


def parse_reminder(text, now=None):
    """Parse a reminder/timer spec into (due_iso, message).

    `due_iso` is a string from datetime.isoformat(timespec='seconds'),
    so identical-format strings compare chronologically. Raises
    ValueError when no time can be understood."""
    now = now or datetime.datetime.now()
    t = (text or "").strip()
    if not t:
        raise ValueError("Please tell me when.")

    # Relative: "in 10 minutes" / "for 2 hours" (or "10 minutes to ...").
    m = _DURATION_RE.search(t)
    if not m:
        m = _BARE_DURATION_RE.search(t)
    if m:
        seconds = int(m.group(1)) * _TIME_UNITS[m.group(2).lower()]
        message = t[: m.start()] + " " + t[m.end():]
        message = message.strip(" ,.:;-") or "Reminder"
        due = now + datetime.timedelta(seconds=seconds)
        return due.isoformat(timespec="seconds"), message

    # Absolute: "at 5pm", "at 17:30", "tomorrow at 9am", "tomorrow".
    m = _CLOCK_RE.search(t)
    if m and (m.group(2) or m.group(3) or m.group(4) or m.group(1) == "tomorrow"):
        day_word = (m.group(1) or "").lower()
        hour = int(m.group(2) or 9)
        minute = int(m.group(3) or 0)
        ampm = (m.group(4) or "").lower()
        if ampm == "pm" and hour < 12:
            hour += 12
        elif ampm == "am" and hour == 12:
            hour = 0
        if not (0 <= hour <= 23 and 0 <= minute <= 59):
            raise ValueError(f"That time doesn't look right: '{text}'")
        due = now.replace(hour=hour, minute=minute, second=0, microsecond=0)
        if day_word == "tomorrow":
            due += datetime.timedelta(days=1)
        else:
            if due <= now:
                due += datetime.timedelta(days=1)  # "at 5pm" when it's already 6pm -> tomorrow
        message = (t[: m.start()] + " " + t[m.end():]).strip(" ,.:;-") or "Reminder"
        return due.isoformat(timespec="seconds"), message

    raise ValueError(f"I couldn't understand when to remind you: '{text}'")


class ReminderManager:
    """Persistent reminder scheduler backed by a MemoryStore."""

    def __init__(self, memory, on_due=None, poll_seconds=5):
        self.memory = memory
        self.on_due = on_due
        self.poll_seconds = poll_seconds
        self._stop = threading.Event()
        self._wake = threading.Event()
        self._thread = threading.Thread(target=self._loop, daemon=True)

    def start(self):
        self._thread.start()

    def stop(self):
        self._stop.set()
        self._wake.set()

    def schedule(self, text, due_iso):
        rid = self.memory.add_reminder(text, due_iso)
        self._wake.set()
        return rid

    def list(self):
        return self.memory.list_reminders()

    def cancel(self, reminder_id_or_text):
        """Cancel by id, or by a substring match on the text."""
        try:
            rid = int(reminder_id_or_text)
            return self.memory.remove_reminder(rid)
        except (TypeError, ValueError):
            pass
        query = str(reminder_id_or_text).lower()
        for r in self.memory.list_reminders():
            if query in r["text"].lower():
                self.memory.remove_reminder(r["id"])
                return True
        return False

    def clear(self):
        return self.memory.clear_reminders()

    def _loop(self):
        while not self._stop.is_set():
            now = datetime.datetime.now().isoformat(timespec="seconds")
            for r in self.memory.due_reminders(now):
                try:
                    if self.on_due is not None:
                        self.on_due(r["text"], r)
                except Exception as e:
                    add_log("reminders", f"on_due failed: {e}")
                self.memory.remove_reminder(r["id"])
            self._wake.wait(timeout=self.poll_seconds)
            self._wake.clear()
