"""Tests for the capability plugins' pure logic (no network/ffmpeg needed),
plus the executor's face-auth gating of powerful plugins."""
import importlib.util
import json
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))


def load_plugin(name):
    spec = importlib.util.spec_from_file_location(f"plugin_test_{name}", REPO_ROOT / "plugins" / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class TestMediaPlugin(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.media = load_plugin("media")

    def test_parse_time(self):
        self.assertEqual(self.media.parse_time("00:10"), 10)
        self.assertEqual(self.media.parse_time("1:02:03"), 3723)
        self.assertEqual(self.media.parse_time("30"), 30)

    def test_build_trim_command(self):
        cmd = self.media.build_trim_command("in.mp4", 10, 30, "out.mp4")
        self.assertEqual(cmd[0], "ffmpeg")
        self.assertIn("-i", cmd)
        self.assertIn("in.mp4", cmd)
        self.assertEqual(cmd[-1], "out.mp4")

    def test_parse_clip(self):
        q, s, e = self.media.parse_clip("cut clip vacation from 00:10 to 00:30")
        self.assertEqual((q, s, e), ("vacation", 10, 30))

        q, s, e = self.media.parse_clip("trim the first 30 seconds of my stream")
        self.assertEqual((q, s, e), ("my stream", 0, 30))

    def test_find_video(self):
        with tempfile.TemporaryDirectory() as d:
            folder = Path(d)
            (folder / "my stream.mp4").write_bytes(b"x")
            found = self.media.find_video("stream", folders=[folder], home=folder)
            self.assertIsNotNone(found)
            self.assertEqual(found.name, "my stream.mp4")


class TestMailPlugin(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.mail = load_plugin("mail")

    def test_decode_subject_plain(self):
        self.assertEqual(self.mail.decode_subject("hello"), "hello")

    def test_decode_subject_encoded(self):
        # RFC 2047 encoded word
        self.assertEqual(self.mail.decode_subject("=?utf-8?q?caf=C3=A9?="), "café")

    def test_format_summary_empty(self):
        self.assertIn("No unread", self.mail.format_summary([]))

    def test_format_summary(self):
        msgs = [{"from": "a@x.com", "subject": "hi"}, {"from": "b@x.com", "subject": "yo"}]
        out = self.mail.format_summary(msgs)
        self.assertIn("2 unread", out)
        self.assertIn("a@x.com: hi", out)

    def test_load_config(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "mail.json"
            p.write_text(json.dumps({"imap_host": "h", "username": "u", "password": "p"}))
            self.assertEqual(self.mail.load_config(p)["username"], "u")

    def test_load_config_missing(self):
        self.assertIsNone(self.mail.load_config(Path(tempfile.mkdtemp()) / "nope.json"))


class TestObsPlugin(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.obs = load_plugin("obs_control")

    def test_build_request(self):
        req = self.obs.build_request("StartStream")
        self.assertEqual(req["op"], 6)
        self.assertEqual(req["d"]["requestType"], "StartStream")

    def test_scene_request(self):
        req = self.obs.scene_request("Gaming")
        self.assertEqual(req["d"]["requestType"], "SetCurrentProgramScene")
        self.assertEqual(req["d"]["sceneName"], "Gaming")


class TestPluginGating(unittest.TestCase):
    """The executor must require face auth for plugins that declare
    shell/network/screen permissions."""

    def test_shell_plugin_requires_auth(self):
        import config
        from core.action_executor import ActionExecutor

        class FakePlugins:
            def permissions(self, name):
                return ["shell"]
            def run(self, name, text, ctx):
                return {"success": True, "message": "ran"}

        with tempfile.TemporaryDirectory() as d:
            executor = ActionExecutor(
                data_dir=Path(d), apps={}, file_index=None,
                plugin_loader=FakePlugins(), llm_reasoner=None, config=config,
            )
            result = executor.execute(
                {"intent": "plugin", "plugin": "x", "arg": "text"}, user=None
            )
            self.assertFalse(result["success"])
            self.assertIn("Face authentication required", result["message"])

            result = executor.execute(
                {"intent": "plugin", "plugin": "x", "arg": "text"}, user="alice"
            )
            self.assertTrue(result["success"])

    def test_benign_plugin_no_auth(self):
        import config
        from core.action_executor import ActionExecutor

        class FakePlugins:
            def permissions(self, name):
                return []
            def run(self, name, text, ctx):
                return {"success": True, "message": "joke"}

        with tempfile.TemporaryDirectory() as d:
            executor = ActionExecutor(
                data_dir=Path(d), apps={}, file_index=None,
                plugin_loader=FakePlugins(), llm_reasoner=None, config=config,
            )
            result = executor.execute(
                {"intent": "plugin", "plugin": "jokes", "arg": "tell me a joke"}, user=None
            )
            self.assertTrue(result["success"])


if __name__ == "__main__":
    unittest.main()
