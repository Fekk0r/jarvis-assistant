"""Tests for the YouTube plugin's pure logic (command parsing, config and
token persistence, video lookup). No network calls are made."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))

import importlib.util  # noqa: E402


def load_youtube():
    spec = importlib.util.spec_from_file_location("youtube_plugin_test", REPO_ROOT / "plugins" / "youtube.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class TestParseUpload(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.yt = load_youtube()

    def test_basic(self):
        q, title = self.yt.parse_upload("upload vacation.mp4 to youtube")
        self.assertEqual(q, "vacation.mp4")
        self.assertIsNone(title)

    def test_with_title(self):
        q, title = self.yt.parse_upload("upload my stream to youtube with title \"My First Stream\"")
        self.assertEqual(q, "my stream")
        self.assertEqual(title, "My First Stream")

    def test_with_titled(self):
        q, title = self.yt.parse_upload("upload clip.mp4 to youtube titled Gamer Moment")
        self.assertEqual(q, "clip.mp4")
        self.assertEqual(title, "Gamer Moment")

    def test_no_file_raises(self):
        with self.assertRaises(ValueError):
            self.yt.parse_upload("upload to youtube")


class TestConfigToken(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.yt = load_youtube()

    def test_load_config(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "youtube.json"
            p.write_text(json.dumps({"client_id": "cid", "client_secret": "cs"}))
            self.assertEqual(self.yt.load_config(p)["client_id"], "cid")

    def test_load_config_missing(self):
        self.assertIsNone(self.yt.load_config(Path(tempfile.mkdtemp()) / "nope.json"))

    def test_token_roundtrip(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "tok.json"
            self.yt.save_token({"refresh_token": "r", "access_token": "a"}, path=p)
            self.assertEqual(self.yt.load_token(p)["refresh_token"], "r")

    def test_flow_roundtrip_and_clear(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "flow.json"
            flow = {"device": {"device_code": "dc", "user_code": "123", "verification_url": "https://g.co"},
                    "file_query": "clip.mp4", "title": "Clip"}
            self.yt.save_flow(flow, path=p)
            self.assertEqual(self.yt.load_flow(p)["file_query"], "clip.mp4")
            self.yt.clear_flow(path=p)
            self.assertIsNone(self.yt.load_flow(p))


class TestFindVideo(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.yt = load_youtube()

    def test_find_video(self):
        with tempfile.TemporaryDirectory() as d:
            folder = Path(d)
            (folder / "my stream.mp4").write_bytes(b"x")
            found = self.yt.find_video("stream", folders=[folder])
            self.assertIsNotNone(found)
            self.assertEqual(found.name, "my stream.mp4")


if __name__ == "__main__":
    unittest.main()
