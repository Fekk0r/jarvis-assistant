"""Scheduled automations -- recurring, cron-like tasks that run without
the user being asked each time.

Say or type:
    "every weekday at 8am open my calendar"
    "every day at 9pm remind me to stretch"
    "every 30 minutes check my mail"
    "list schedules" / "cancel schedule <id>"

Security model: creating a schedule is a privileged intent (face-gated).
Once created, firing is considered pre-authorized -- that's the whole
point of an automation. Dangerous intents (shutdown/restart) are never
auto-fired; they're skipped and logged instead.

Scheduling specs:
    {"type": "interval", "seconds": N}
    {"type": "daily", "time": "HH:MM", "days": [0..6]}   # 0 = Monday
"""
import datetime
import json
import re
import threading

from core.logging_utils import add_log

DAY_NAMES = {
    "monday": 0, "tuesday": 1, "wednesday": 2, "thursday": 3,
    "friday": 4, "saturday": 5, "sunday": 6,
    "mon": 0, "tue": 1, "wed": 2, "thu": 3, "fri": 4, "sat": 5, "sun": 6,
}

_TIME_RE = re.compile(
    r"every\s+(weekdays?|weekends?|weekday|weekend|daily|day|monday|tuesday|wednesday|thursday|friday|saturday|sunday|mon|tue|wed|thu|fri|sat|sun)\s+(?:at\s+)?(\d{1,2})(?::(\d{2}))?\s*(am|pm)?\b",
    re.IGNORECASE,
)
_INTERVAL_RE = re.compile(r"every\s+(\d+)\s*(seconds?|minutes?|hours?)\b", re.IGNORECASE)
_HOURLY_RE = re.compile(r"every\s+hour\b", re.IGNORECASE)


def _to_24h(hour: int, minute: int, ampm: str):
    ampm = (ampm or "").lower()
    if ampm == "pm" and hour < 12:
        hour += 12
    elif ampm == "am" and hour == 12:
        hour = 0
    if not (0 <= hour <= 23 and 0 <= minute <= 59):
        raise ValueError("bad time")
    return hour, minute


def _days_for(word: str):
    w = word.lower()
    if w in ("weekday", "weekdays"):
        return [0, 1, 2, 3, 4]
    if w in ("weekend", "weekends"):
        return [5, 6]
    if w in ("daily", "day"):
        return [0, 1, 2, 3, 4, 5, 6]
    if w in DAY_NAMES:
        return [DAY_NAMES[w]]
    raise ValueError(f"unknown day '{w}'")


def parse_schedule(text: str):
    """Parse a schedule command into (spec, command_text).

    Raises ValueError with a friendly message when unparseable."""
    t = (text or "").strip()
    if not t:
        raise ValueError("Say something like 'every weekday at 8am open my calendar'.")

    m = _TIME_RE.search(t)
    if m:
        day_word = m.group(1)
        hour = int(m.group(2))
        minute = int(m.group(3) or 0)
        ampm = m.group(4)
        hour, minute = _to_24h(hour, minute, ampm)
        days = _days_for(day_word)
        spec = {"type": "daily", "time": f"{hour:02d}:{minute:02d}", "days": days}
        command = (t[: m.start()] + " " + t[m.end():]).strip()
        if not command:
            raise ValueError("What should I do at that time?")
        return spec, command

    m = _HOURLY_RE.search(t)
    if m:
        command = (t[: m.start()] + " " + t[m.end():]).strip()
        if not command:
            raise ValueError("What should I do every hour?")
        return {"type": "interval", "seconds": 3600}, command

    m = _INTERVAL_RE.search(t)
    if m:
        n = int(m.group(1))
        unit = m.group(2).lower()
        seconds = n * (60 if unit.startswith("min") else 3600)
        command = (t[: m.start()] + " " + t[m.end():]).strip()
        if not command:
            raise ValueError("What should I do on that interval?")
        return {"type": "interval", "seconds": seconds}, command

    raise ValueError(f"I couldn't understand that schedule: '{text}'")


def compute_next_due(spec: dict, now: datetime.datetime) -> str:
    """Return the next fire time (iso string) strictly after `now`."""
    if spec.get("type") == "interval":
        due = now + datetime.timedelta(seconds=int(spec["seconds"]))
        return due.isoformat(timespec="seconds")

    if spec.get("type") == "daily":
        hh, mm = (int(x) for x in str(spec["time"]).split(":"))
        days = set(spec.get("days", [0, 1, 2, 3, 4, 5, 6]))
        for offset in range(0, 8):
            candidate = (now + datetime.timedelta(days=offset)).replace(
                hour=hh, minute=mm, second=0, microsecond=0)
            if candidate.weekday() in days and candidate > now:
                return candidate.isoformat(timespec="seconds")
        # Safety net (shouldn't happen): +7 days.
        candidate = now.replace(hour=hh, minute=mm, second=0, microsecond=0) + datetime.timedelta(days=7)
        return candidate.isoformat(timespec="seconds")

    raise ValueError(f"unknown schedule spec: {spec}")


class AutomationManager:
    """Persistent scheduler that fires stored intents when due."""

    def __init__(self, memory, runner, dangerous=None, poll_seconds=30):
        self.memory = memory
        self.runner = runner          # callable(intent_data) -> result dict
        self.dangerous = dangerous or set()
        self.poll_seconds = poll_seconds
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._loop, daemon=True)

    def start(self):
        self._thread.start()

    def stop(self):
        self._stop.set()

    def add(self, spec: dict, intent_data: dict):
        next_due = compute_next_due(spec, datetime.datetime.now())
        return self.memory.add_schedule(spec, intent_data, next_due)

    def list(self):
        return self.memory.list_schedules()

    def cancel(self, schedule_id):
        try:
            return self.memory.remove_schedule(int(schedule_id))
        except (TypeError, ValueError):
            return False

    def poll(self):
        """Fire due schedules and reschedule them. Safe to call from tests."""
        now = datetime.datetime.now()
        now_iso = now.isoformat(timespec="seconds")
        for sched in self.memory.due_schedules(now_iso):
            spec = json.loads(sched["spec"]) if isinstance(sched["spec"], str) else sched["spec"]
            intent_data = json.loads(sched["intent_json"]) if isinstance(sched["intent_json"], str) else sched["intent_json"]
            intent = intent_data.get("intent", "unknown")
            if intent in self.dangerous:
                add_log("automation", f"Skipped dangerous scheduled intent '{intent}'.")
            else:
                try:
                    result = self.runner(intent_data)
                    add_log("automation", f"Ran scheduled '{intent}': {result.get('message', '')}")
                except Exception as e:
                    add_log("automation", f"Scheduled '{intent}' failed: {e}")
            self.memory.update_schedule_next_due(sched["id"], compute_next_due(spec, now))

    def _loop(self):
        while not self._stop.is_set():
            try:
                self.poll()
            except Exception as e:
                add_log("automation", f"poll error: {e}")
            self._stop.wait(timeout=self.poll_seconds)
