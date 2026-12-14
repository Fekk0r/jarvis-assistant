"""Tests for the web plugin's request parsing (plugins/web.py)."""
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "plugins"))

from plugins.web import parse_request, handle  # noqa: E402


class TestParseRequest(unittest.TestCase):
    def test_look_up(self):
        self.assertEqual(parse_request("look up the weather in Brescia"),
                         ("search", "the weather in Brescia"))

    def test_search_the_web(self):
        self.assertEqual(parse_request("search the web for Qwen3 6GB VRAM"),
                         ("search", "Qwen3 6GB VRAM"))

    def test_web_say(self):
        self.assertEqual(parse_request("what does the web say about the new Qwen"),
                         ("search", "the new Qwen"))

    def test_fetch_url(self):
        self.assertEqual(parse_request("fetch https://en.wikipedia.org/wiki/Mistral"),
                         ("fetch", "https://en.wikipedia.org/wiki/Mistral"))

    def test_browse_url(self):
        self.assertEqual(parse_request("browse https://example.com/page"),
                         ("fetch", "https://example.com/page"))

    def test_unknown(self):
        self.assertEqual(parse_request("tell me a joke"), (None, None))


class TestHandle(unittest.TestCase):
    def test_look_up_returns_results(self):
        with mock.patch("core.web.search", return_value=[
                {"title": "T", "url": "https://example.com"}]):
            result = handle("look up the weather", {})
        self.assertTrue(result["success"])
        self.assertIn("https://example.com", result["message"])

    def test_look_up_no_results(self):
        with mock.patch("core.web.search", return_value=[]):
            result = handle("look up the weather", {})
        self.assertFalse(result["success"])

    def test_fetch_returns_snippet(self):
        with mock.patch("core.web.fetch", return_value="Hello world, this is a page."):
            result = handle("fetch https://example.com/page", {})
        self.assertTrue(result["success"])
        self.assertIn("Hello world", result["message"])

    def test_fetch_failure(self):
        with mock.patch("core.web.fetch", return_value=None):
            result = handle("fetch https://example.com/page", {})
        self.assertFalse(result["success"])


if __name__ == "__main__":
    unittest.main()
