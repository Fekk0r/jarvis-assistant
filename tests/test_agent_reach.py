"""Tests for agent_reach -- the autonomous search -> fetch -> grounded
answer loop that fills the assistant's own knowledge gaps."""
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from core import agent_reach  # noqa: E402


class TestResearch(unittest.TestCase):
    def test_builds_context_from_pages(self):
        with mock.patch("core.web.search", return_value=[
                {"url": "https://a.com", "title": "A"},
                {"url": "https://b.com", "title": "B"},
                {"url": "https://c.com", "title": "C"}]), \
             mock.patch("core.web.fetch", side_effect=["text from a", None, "text from c"]):
            pages = agent_reach.research("question")
        self.assertEqual(pages, [
            ("text from a", "https://a.com"),
            ("text from c", "https://c.com"),
        ])

    def test_offline_returns_empty(self):
        with mock.patch("core.web.search", return_value=[]):
            self.assertEqual(agent_reach.research("q"), [])

    def test_respects_max_pages(self):
        with mock.patch("core.web.search",
                        return_value=[{"url": f"https://{i}.com"} for i in range(5)]), \
             mock.patch("core.web.fetch", return_value="x"):
            pages = agent_reach.research("q", max_pages=2)
        self.assertEqual(len(pages), 2)

    def test_search_exception_is_caught(self):
        with mock.patch("core.web.search", side_effect=RuntimeError("boom")):
            self.assertEqual(agent_reach.research("q"), [])


class TestAnswer(unittest.TestCase):
    def test_grounded_answer(self):
        with mock.patch("core.agent_reach.research",
                        return_value=[("hello world", "https://a.com")]), \
             mock.patch("core.llm_reasoner.answer_with_sources",
                        return_value="Hello there!"):
            result = agent_reach.answer("q")
        self.assertTrue(result["success"])
        self.assertEqual(result["message"], "Hello there!")
        self.assertEqual(result["sources"], ["https://a.com"])

    def test_offline_returns_none(self):
        with mock.patch("core.agent_reach.research", return_value=[]):
            self.assertIsNone(agent_reach.answer("q"))

    def test_llm_down_returns_none(self):
        with mock.patch("core.agent_reach.research",
                        return_value=[("x", "https://a.com")]), \
             mock.patch("core.llm_reasoner.answer_with_sources", return_value=None):
            self.assertIsNone(agent_reach.answer("q"))


if __name__ == "__main__":
    unittest.main()
