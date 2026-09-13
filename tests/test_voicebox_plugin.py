"""Tests for plugins/voicebox.py -- the local TTS bridge to the vendored
Voicebox backend, with the network mocked."""
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "plugins"))

import plugins.voicebox as vb  # noqa: E402


class TestVoiceboxStatus(unittest.TestCase):
    def test_status_up(self):
        fake = mock.Mock()
        fake.json.return_value = {"status": "ok"}
        with mock.patch("plugins.voicebox.requests.get", return_value=fake):
            ok, msg = vb._status()
        self.assertTrue(ok)
        self.assertIn("up", msg)

    def test_status_down(self):
        with mock.patch("plugins.voicebox.requests.get",
                        side_effect=Exception("refused")):
            ok, msg = vb._status()
        self.assertFalse(ok)
        self.assertIn("not reachable", msg)


class TestVoiceboxSpeak(unittest.TestCase):
    def test_speak_success(self):
        fake = mock.Mock()
        fake.json.return_value = {"id": "g1", "status": "generating", "audio_path": "/a.wav"}
        with mock.patch("plugins.voicebox.requests.post", return_value=fake) as post:
            ok, msg = vb._speak("hello world")
        self.assertTrue(ok)
        self.assertIn("g1", msg)
        post.assert_called_once()

    def test_speak_rejected(self):
        err = __import__("requests").exceptions.HTTPError("422")
        with mock.patch("plugins.voicebox.requests.post", side_effect=err):
            ok, msg = vb._speak("hello")
        self.assertFalse(ok)


class TestVoiceboxHandle(unittest.TestCase):
    def test_status_phrase(self):
        with mock.patch("plugins.voicebox._status", return_value=(True, "up")):
            result = vb.handle("voicebox status", {})
        self.assertTrue(result["success"])

    def test_speak_phrase(self):
        with mock.patch("plugins.voicebox._speak", return_value=(True, "Synthesized 'x' (g1)")):
            result = vb.handle("speak with voicebox hello there", {})
        self.assertTrue(result["success"])
        self.assertIn("g1", result["message"])

    def test_down_reports_setup(self):
        with mock.patch("plugins.voicebox._status",
                        return_value=(False, "not reachable")):
            result = vb.handle("voicebox", {})
        self.assertFalse(result["success"])
        self.assertIn("To use it", result["message"])


if __name__ == "__main__":
    unittest.main()
