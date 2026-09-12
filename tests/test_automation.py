"""Tests for scheduled automations (parsing, next-due computation, firing)."""
import datetime
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from core.automation import (  # noqa: E402
    AutomationManager, compute_next_due, parse_schedule,
)
from core.memory import MemoryStore  # noqa: E402

NOW = datetime.datetime(2026, 9, 12, 15, 0, 0)  # a Saturday


class TestParseSchedule(unittest.TestCase):
    def test_weekday_daily(self):
        spec, command = parse_schedule("every weekday at 8am open my calendar")
        self.assertEqual(spec, {"type": "daily", "time": "08:00", "days": [0, 1, 2, 3, 4]})
        self.assertEqual(command, "open my calendar")

    def test_weekend(self):
        spec, _ = parse_schedule("every weekend at 10am open obs")
        self.assertEqual(spec["days"], [5, 6])

    def test_specific_day_pm(self):
        spec, _ = parse_schedule("every monday at 5:30pm open excel")
        self.assertEqual(spec, {"type": "daily", "time": "17:30", "days": [0]})

    def test_interval_minutes(self):
        spec, command = parse_schedule("every 30 minutes check my mail")
        self.assertEqual(spec, {"type": "interval", "seconds": 1800})
        self.assertEqual(command, "check my mail")

    def test_every_hour(self):
        spec, command = parse_schedule("every hour check mail")
        self.assertEqual(spec, {"type": "interval", "seconds": 3600})
        self.assertEqual(command, "check mail")

    def test_unparseable(self):
        with self.assertRaises(ValueError):
            parse_schedule("banana")


class TestComputeNextDue(unittest.TestCase):
    def test_interval(self):
        due = compute_next_due({"type": "interval", "seconds": 1800}, NOW)
        self.assertEqual(due, "2026-09-12T15:30:00")

    def test_daily_same_day_future(self):
        due = compute_next_due({"type": "daily", "time": "18:00", "days": [0, 1, 2, 3, 4, 5, 6]}, NOW)
        self.assertEqual(due, "2026-09-12T18:00:00")

    def test_daily_rolls_to_next_allowed_day(self):
        # Now is Saturday (weekday 5); next weekday is Monday (0).
        due = compute_next_due({"type": "daily", "time": "08:00", "days": [0, 1, 2, 3, 4]}, NOW)
        self.assertEqual(due, "2026-09-14T08:00:00")

    def test_daily_past_time_rolls_to_tomorrow(self):
        due = compute_next_due({"type": "daily", "time": "09:00", "days": [0, 1, 2, 3, 4, 5, 6]}, NOW)
        self.assertEqual(due, "2026-09-13T09:00:00")


class TestAutomationManager(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.mem = MemoryStore(Path(self._tmp.name) / "m.db")
        self.fired = []
        self.manager = AutomationManager(
            self.mem,
            runner=lambda intent_data: self.fired.append(intent_data),
            dangerous={"shutdown"},
        )

    def tearDown(self):
        self.manager.stop()
        self._tmp.cleanup()

    def test_add_list_cancel(self):
        self.manager.add({"type": "interval", "seconds": 60}, {"intent": "open_app", "arg": "notepad"})
        items = self.manager.list()
        self.assertEqual(len(items), 1)
        self.assertTrue(self.manager.cancel(items[0]["id"]))
        self.assertEqual(self.manager.list(), [])

    def test_fires_due_interval(self):
        past = (datetime.datetime.now() - datetime.timedelta(seconds=1)).isoformat(timespec="seconds")
        self.manager.memory.add_schedule({"type": "interval", "seconds": 60},
                                         {"intent": "open_app", "arg": "notepad"}, past)
        self.manager.poll()
        self.assertEqual(len(self.fired), 1)
        # Rescheduled into the future.
        self.assertEqual(len(self.manager.list()), 1)
        self.assertIsNone(self.manager.list()[0].get("next_due") is None or None)
        # Not due again immediately.
        self.manager.poll()
        self.assertEqual(len(self.fired), 1)

    def test_dangerous_intent_skipped(self):
        past = (datetime.datetime.now() - datetime.timedelta(seconds=1)).isoformat(timespec="seconds")
        self.manager.memory.add_schedule({"type": "interval", "seconds": 60},
                                         {"intent": "shutdown"}, past)
        self.manager.poll()
        self.assertEqual(self.fired, [])
        # Still rescheduled so it can be retried later (but never fired).
        self.assertEqual(len(self.manager.list()), 1)


if __name__ == "__main__":
    unittest.main()
