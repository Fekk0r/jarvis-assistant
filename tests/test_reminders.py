"""Tests for the reminder time parser and the scheduler."""
import datetime
import sys
import tempfile
import time
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from core.reminders import parse_reminder, ReminderManager  # noqa: E402
from core.memory import MemoryStore  # noqa: E402

NOW = datetime.datetime(2026, 9, 12, 15, 0, 0)


class TestParseReminder(unittest.TestCase):
    def test_in_minutes(self):
        due, msg = parse_reminder("in 10 minutes", now=NOW)
        self.assertEqual(due, "2026-09-12T15:10:00")
        self.assertEqual(msg, "Reminder")

    def test_in_minutes_with_message(self):
        due, msg = parse_reminder("call mom in 10 minutes", now=NOW)
        self.assertEqual(due, "2026-09-12T15:10:00")
        self.assertEqual(msg, "call mom")

    def test_bare_duration(self):
        due, _ = parse_reminder("10 minutes", now=NOW)
        self.assertEqual(due, "2026-09-12T15:10:00")

    def test_for_hours(self):
        due, _ = parse_reminder("for 2 hours", now=NOW)
        self.assertEqual(due, "2026-09-12T17:00:00")

    def test_at_pm(self):
        due, msg = parse_reminder("call mom at 5pm", now=NOW)
        self.assertEqual(due, "2026-09-12T17:00:00")
        self.assertEqual(msg, "call mom")

    def test_at_24h(self):
        due, _ = parse_reminder("stand up at 17:30", now=NOW)
        self.assertEqual(due, "2026-09-12T17:30:00")

    def test_at_past_time_rolls_to_tomorrow(self):
        due, _ = parse_reminder("at 9am", now=NOW)  # it's 3pm now
        self.assertEqual(due, "2026-09-13T09:00:00")

    def test_tomorrow_at(self):
        due, _ = parse_reminder("tomorrow at 9am", now=NOW)
        self.assertEqual(due, "2026-09-13T09:00:00")

    def test_unparseable_raises(self):
        with self.assertRaises(ValueError):
            parse_reminder("sometime never", now=NOW)
        with self.assertRaises(ValueError):
            parse_reminder("", now=NOW)


class TestReminderManager(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.mem = MemoryStore(Path(self._tmp.name) / "m.db")
        self.fired = []
        self.manager = ReminderManager(self.mem, on_due=lambda text, r: self.fired.append(text))

    def tearDown(self):
        self.manager.stop()
        self._tmp.cleanup()

    def test_due_fires_and_is_removed(self):
        past = (datetime.datetime.now() - datetime.timedelta(seconds=1)).isoformat(timespec="seconds")
        self.manager.schedule("buy milk", past)
        self.manager.start()
        # Wait for the poll loop to fire it.
        deadline = time.time() + 10
        while time.time() < deadline and not self.fired:
            time.sleep(0.1)
        self.assertIn("buy milk", self.fired)
        self.assertEqual(self.mem.list_reminders(), [])

    def test_future_not_fired(self):
        future = (datetime.datetime.now() + datetime.timedelta(hours=1)).isoformat(timespec="seconds")
        self.manager.schedule("later thing", future)
        self.manager.start()
        time.sleep(1)
        self.assertEqual(self.fired, [])
        self.assertEqual(len(self.mem.list_reminders()), 1)

    def test_cancel_by_id_and_text(self):
        past = (datetime.datetime.now() - datetime.timedelta(seconds=1)).isoformat(timespec="seconds")
        rid = self.manager.schedule("call bob", past)
        self.assertTrue(self.manager.cancel(rid))
        self.manager.schedule("call carol", past)
        self.assertTrue(self.manager.cancel("carol"))
        self.assertEqual(self.mem.list_reminders(), [])

    def test_clear(self):
        past = (datetime.datetime.now() - datetime.timedelta(seconds=1)).isoformat(timespec="seconds")
        self.manager.schedule("a", past)
        self.manager.schedule("b", past)
        self.assertEqual(self.manager.clear(), 2)


if __name__ == "__main__":
    unittest.main()
