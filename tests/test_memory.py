"""Tests for the SQLite-backed long-term memory store."""
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from core.memory import MemoryStore  # noqa: E402


class TestMemoryStore(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.mem = MemoryStore(Path(self._tmp.name) / "memory.db")

    def tearDown(self):
        self._tmp.cleanup()

    # ---- facts ----
    def test_remember_and_recall_fact(self):
        self.mem.remember_fact("wifi password", "hunter2")
        fact = self.mem.recall_fact("WiFi Password")  # case-insensitive
        self.assertIsNotNone(fact)
        self.assertEqual(fact["value"], "hunter2")
        self.assertEqual(fact["source"], "user")

    def test_remember_overwrites(self):
        self.mem.remember_fact("city", "rome")
        self.mem.remember_fact("city", "milan", source="assistant", confidence=0.9)
        fact = self.mem.recall_fact("city")
        self.assertEqual(fact["value"], "milan")
        self.assertEqual(fact["source"], "assistant")
        self.assertEqual(fact["confidence"], 0.9)

    def test_forget_fact(self):
        self.mem.remember_fact("todo", "buy milk")
        self.assertTrue(self.mem.forget_fact("todo"))
        self.assertIsNone(self.mem.recall_fact("todo"))
        self.assertFalse(self.mem.forget_fact("todo"))

    def test_recall_missing_returns_none(self):
        self.assertIsNone(self.mem.recall_fact("does not exist"))

    def test_search_facts_by_value(self):
        self.mem.remember_fact("wifi password", "hunter2")
        results = self.mem.search_facts("hunter")
        self.assertTrue(any(r["key"] == "wifi password" for r in results))

    def test_search_facts_close_key_match(self):
        self.mem.remember_fact("moms birthday", "jan 5")
        results = self.mem.search_facts("mom birthday")
        self.assertTrue(any(r["key"] == "moms birthday" for r in results))

    def test_empty_fact_key_rejected(self):
        with self.assertRaises(ValueError):
            self.mem.remember_fact("   ", "value")

    # ---- episodes ----
    def test_log_and_recent_episodes(self):
        self.mem.log_episode("uploaded VOD", category="stream", payload={"hours": 2.2})
        self.mem.log_episode("trimmed silence", category="edit")
        recent = self.mem.recent_episodes()
        self.assertEqual(len(recent), 2)
        # Most recent first.
        self.assertEqual(recent[0]["summary"], "trimmed silence")

    def test_episodes_filter_by_category(self):
        self.mem.log_episode("uploaded VOD", category="stream")
        self.mem.log_episode("trimmed silence", category="edit")
        stream = self.mem.recent_episodes(category="stream")
        self.assertEqual(len(stream), 1)
        self.assertEqual(stream[0]["summary"], "uploaded VOD")

    def test_search_episodes(self):
        self.mem.log_episode("uploaded VOD")
        self.mem.log_episode("checked email")
        hits = self.mem.search_episodes("email")
        self.assertEqual(len(hits), 1)
        self.assertEqual(hits[0]["summary"], "checked email")

    def test_empty_episode_rejected(self):
        with self.assertRaises(ValueError):
            self.mem.log_episode("   ")

    # ---- preferences ----
    def test_preferences(self):
        self.assertIsNone(self.mem.get_preference("record_resolution"))
        self.assertEqual(self.mem.get_preference("record_resolution", "1080p"), "1080p")
        self.mem.set_preference("record_resolution", "4k")
        self.assertEqual(self.mem.get_preference("record_resolution"), "4k")

    # ---- skills registry ----
    def test_skill_registry_lifecycle(self):
        self.mem.record_skill(
            "clip_highlights", origin="github",
            source="https://github.com/example/clip_highlights",
            ref="abc123def", sha256="deadbeef",
            permissions=["files", "shell"], status="pending",
        )
        skill = self.mem.get_skill("clip_highlights")
        self.assertEqual(skill["origin"], "github")
        self.assertEqual(skill["ref"], "abc123def")
        self.assertEqual(skill["status"], "pending")

        self.mem.update_skill_status(
            "clip_highlights", status="installed", tests_passed=14, tests_total=14
        )
        skill = self.mem.get_skill("clip_highlights")
        self.assertEqual(skill["status"], "installed")
        self.assertEqual(skill["tests_passed"], 14)
        self.assertIsNotNone(skill["installed_at"])

        self.mem.update_skill_status("clip_highlights", status="rolled_back", rollback=True)
        skill = self.mem.get_skill("clip_highlights")
        self.assertEqual(skill["status"], "rolled_back")
        self.assertEqual(skill["rollbacks"], 1)

    def test_list_skills(self):
        self.mem.record_skill("a_skill", origin="generated")
        self.mem.record_skill("b_skill", origin="user")
        names = [s["name"] for s in self.mem.list_skills()]
        self.assertEqual(names, ["a_skill", "b_skill"])


if __name__ == "__main__":
    unittest.main()
