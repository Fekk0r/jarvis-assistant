"""Tests for the persistent audit log (file rotation, get_logs)."""
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from core import logging_utils  # noqa: E402


class TestLogging(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self._dir = Path(self._tmp.name)
        self._orig = logging_utils._LOG_FILE
        logging_utils.set_log_file(self._dir / "jarvis.log")

    def tearDown(self):
        logging_utils.set_log_file(self._orig)  # back to None
        logging_utils.set_max_bytes(logging_utils._DEFAULT_MAX_BYTES)
        self._tmp.cleanup()

    def test_appends_to_file(self):
        logging_utils.add_log("test", "hello world")
        content = (self._dir / "jarvis.log").read_text()
        self.assertIn("hello world", content)
        self.assertIn("test", content)

    def test_in_memory_logs(self):
        before = len(logging_utils.get_logs(1000))
        logging_utils.add_log("test", "one")
        logging_utils.add_log("test", "two")
        logs = logging_utils.get_logs(10)
        self.assertGreaterEqual(len(logs), 2)
        self.assertEqual(logs[-1]["message"], "two")

    def test_rotation(self):
        logging_utils.set_max_bytes(120)  # tiny, forces rotation
        for i in range(20):
            logging_utils.add_log("test", "x" * 40)
        log = self._dir / "jarvis.log"
        self.assertTrue(log.exists())
        # Rotation produces .1 backup at least once.
        self.assertTrue((self._dir / "jarvis.log.1").exists())
        # Current file never exceeds the cap by much.
        self.assertLessEqual(log.stat().st_size, 120 + 200)


if __name__ == "__main__":
    unittest.main()
