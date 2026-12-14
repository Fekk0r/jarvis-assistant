"""Tests for the web skill-acquisition path ('agent reach'): intent
parsing plus the executor's download -> pipeline flow, with the network
mocked out."""
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import config  # noqa: E402
from core.memory import MemoryStore  # noqa: E402
from core.plugin_loader import PluginLoader  # noqa: E402
from core.skill_manager import SkillManager  # noqa: E402
from core.action_executor import ActionExecutor  # noqa: E402
from core.intent_parser import parse_command  # noqa: E402
import core.llm_reasoner as llm_reasoner  # noqa: E402


BENIGN = '''PLUGIN_NAME = "hello_skill"
TRIGGERS = ["say hello skill"]
def handle(text, context):
    return {"success": True, "message": "hello"}
'''


class TestFetchSkillIntent(unittest.TestCase):
    def test_fetch_skill_url(self):
        self.assertEqual(
            parse_command("fetch skill https://github.com/user/repo/blob/main/s.py"),
            {"intent": "fetch_skill", "arg": "https://github.com/user/repo/blob/main/s.py"},
        )

    def test_download_skill_url(self):
        self.assertEqual(
            parse_command("download a plugin from https://example.com/x.py"),
            {"intent": "fetch_skill", "arg": "https://example.com/x.py"},
        )

    def test_find_skill(self):
        self.assertEqual(
            parse_command("find me a skill for weather"),
            {"intent": "fetch_skill", "arg": "weather"},
        )

    def test_url_case_is_preserved(self):
        # URL paths are case-sensitive; the parser must not lowercase them.
        self.assertEqual(
            parse_command("fetch skill https://github.com/User/Repo/blob/main/File.py"),
            {"intent": "fetch_skill", "arg": "https://github.com/User/Repo/blob/main/File.py"},
        )

    def test_get_agent(self):
        self.assertEqual(
            parse_command("get an agent to control my browser"),
            {"intent": "fetch_skill", "arg": "control my browser"},
        )

    def test_plain_search_unaffected(self):
        # A generic web search is NOT skill acquisition.
        self.assertEqual(parse_command("search for new movies"),
                         {"intent": "search", "arg": "new movies"})


class TestFetchSkillExecutor(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        root = Path(self._tmp.name)
        plugins = root / "plugins"
        plugins.mkdir()
        self.mem = MemoryStore(root / "m.db")
        self.loader = PluginLoader(plugins)
        self.sm = SkillManager(self.loader, memory=self.mem, autonomy_level=4)
        self.ex = ActionExecutor(
            data_dir=root, apps={}, file_index=None, plugin_loader=self.loader,
            llm_reasoner=llm_reasoner, config=config,
            memory=self.mem, skill_manager=self.sm,
        )

    def tearDown(self):
        self._tmp.cleanup()

    def test_downloads_and_installs_from_url(self):
        with mock.patch("core.web.fetch_code", return_value=BENIGN) as fetch:
            result = self.ex._do_fetch_skill(
                "https://github.com/user/repo/blob/main/hello.py", "alice", {})
        self.assertTrue(result["success"], result)
        fetch.assert_called_once()
        self.assertIn("hello_skill", self.loader.plugins)
        skill = self.mem.get_skill("hello_skill")
        self.assertEqual(skill["origin"], "web")
        self.assertIn("github.com/user/repo", skill["source"])

    def test_search_fallback_used_when_no_url(self):
        with mock.patch("core.web.search", return_value=[
                {"url": "https://github.com/u/r/blob/main/hello.py"}]) as search, \
             mock.patch("core.web.fetch_code", return_value=BENIGN) as fetch:
            result = self.ex._do_fetch_skill("weather", "alice", {})
        self.assertTrue(result["success"], result)
        search.assert_called_once()
        fetch.assert_called_once()

    def test_html_page_rejected(self):
        with mock.patch("core.web.fetch_code", return_value="<!DOCTYPE html><html><body>hi"):
            result = self.ex._do_fetch_skill("https://example.com/page", "alice", {})
        self.assertFalse(result["success"])
        self.assertIn("page", result["message"].lower())
        self.assertNotIn("hello_skill", self.loader.plugins)

    def test_failed_download_is_graceful(self):
        with mock.patch("core.web.fetch_code", return_value=None):
            result = self.ex._do_fetch_skill("https://example.com/x.py", "alice", {})
        self.assertFalse(result["success"])
        self.assertIn("couldn't download", result["message"].lower())

    def test_disabled_web_blocks_skill_fetch(self):
        with mock.patch.object(config, "WEB_ENABLED", False):
            result = self.ex._do_fetch_skill("https://example.com/x.py", "alice", {})
        self.assertFalse(result["success"])
        self.assertIn("disabled", result["message"].lower())


if __name__ == "__main__":
    unittest.main()
