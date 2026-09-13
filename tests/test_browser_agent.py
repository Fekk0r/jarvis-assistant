"""Tests for the browser-use adapter plugin (plugins/browser_agent.py) --
parsing and the graceful-degradation paths, with browser-use mocked."""
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "plugins"))

from plugins.browser_agent import parse_task, _extract_result, handle  # noqa: E402


class TestParseTask(unittest.TestCase):
    def test_strips_verb_phrases(self):
        self.assertEqual(parse_task("use the browser to find flights"), "find flights")
        self.assertEqual(parse_task("browse to https://x.com and summarize"),
                         "https://x.com and summarize")
        self.assertEqual(parse_task("have the browser to buy milk"), "buy milk")

    def test_plain_task_passthrough(self):
        self.assertEqual(parse_task("find flights"), "find flights")


class TestExtractResult(unittest.TestCase):
    def test_final_result_callable(self):
        class R:
            def final_result(self):
                return "the answer"
        self.assertEqual(_extract_result(R(), None), "the answer")

    def test_string_result(self):
        self.assertEqual(_extract_result("plain answer", None), "plain answer")

    def test_none_result(self):
        self.assertIn("nothing", _extract_result(None, None).lower())


class TestHandle(unittest.TestCase):
    def test_missing_package_returns_setup_steps(self):
        with mock.patch("plugins.browser_agent._run_browser_use", return_value=None):
            result = handle("use the browser to find flights", {})
        self.assertFalse(result["success"])
        self.assertIn("browser-use", result["message"])
        self.assertIn("playwright", result["message"])

    def test_success(self):
        with mock.patch("plugins.browser_agent._run_browser_use",
                        return_value="Found 3 flights under $500"):
            result = handle("use the browser to find flights", {})
        self.assertTrue(result["success"])
        self.assertIn("3 flights", result["message"])

    def test_timeout_is_graceful(self):
        with mock.patch("plugins.browser_agent._run_browser_use",
                        side_effect=TimeoutError("browser agent timed out")):
            result = handle("use the browser to find flights", {})
        self.assertFalse(result["success"])
        self.assertIn("timed out", result["message"])

    def test_empty_task(self):
        result = handle("use the browser", {})
        self.assertFalse(result["success"])
        self.assertIn("What should I do", result["message"])


if __name__ == "__main__":
    unittest.main()
