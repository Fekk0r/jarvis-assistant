"""Tests for core.agent_reach_gateway -- the bridge to the vendored
Agent-Reach (Panniantong/Agent-Reach) package, with graceful fallback."""
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from core import agent_reach_gateway as gw  # noqa: E402


class TestGateway(unittest.TestCase):
    def test_read_prefers_jina(self):
        with mock.patch("core.web._fetch_jina", return_value="# Markdown from Jina") as jina, \
             mock.patch("core.web.fetch") as fetch:
            self.assertEqual(gw.read("https://example.com"), "# Markdown from Jina")
            jina.assert_called_once_with("https://example.com")
            fetch.assert_not_called()

    def test_read_falls_back_to_web_fetch(self):
        with mock.patch("core.web._fetch_jina", return_value=None), \
             mock.patch("core.web.fetch", return_value="plain text") as fetch:
            self.assertEqual(gw.read("https://example.com"), "plain text")
            fetch.assert_called_once_with("https://example.com")

    def test_search_delegates_to_core_web(self):
        with mock.patch("core.web.search", return_value=[{"url": "https://a.com"}]) as s:
            self.assertEqual(gw.search("q", limit=3), [{"url": "https://a.com"}])
            s.assert_called_once_with("q", limit=3)

    def test_doctor_degrades_gracefully(self):
        with mock.patch("core.vendor.ensure_agent_reach",
                        side_effect=ImportError("no yaml")):
            report = gw.doctor()
        self.assertIn("built-in web layer", report)


if __name__ == "__main__":
    unittest.main()
