"""Tests for the self-diagnostics module (non-destructive, no network)."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from core.diagnostics import run_diagnostics, summarize  # noqa: E402


class TestDiagnostics(unittest.TestCase):
    def test_run_returns_expected_keys(self):
        checks = run_diagnostics()
        for key in ("python", "os", "ffmpeg", "packages", "face_model",
                    "password_set", "ollama"):
            self.assertIn(key, checks)
        self.assertIn("psutil", checks["packages"])
        self.assertIsInstance(checks["ollama"]["reachable"], bool)

    def test_summarize_no_crash(self):
        checks = run_diagnostics()
        text = summarize(checks)
        self.assertIsInstance(text, str)
        self.assertTrue(text)  # always produces something


if __name__ == "__main__":
    unittest.main()
