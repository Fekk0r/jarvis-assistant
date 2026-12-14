"""Tests for the Assistant Lock password fallback, including the legacy
(unsalted sha256) format still accepted after upgrading."""
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from core import lock_auth  # noqa: E402


class TestLockAuth(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self._orig = lock_auth._PASSWORD_FILE
        lock_auth._PASSWORD_FILE = Path(self._tmp.name) / "lock_password.hash"

    def tearDown(self):
        lock_auth._PASSWORD_FILE = self._orig
        self._tmp.cleanup()

    def test_set_and_check(self):
        self.assertFalse(lock_auth.password_is_set())
        lock_auth.set_password("hunter2")
        self.assertTrue(lock_auth.password_is_set())
        self.assertTrue(lock_auth.check_password("hunter2"))
        self.assertFalse(lock_auth.check_password("wrong"))
        self.assertFalse(lock_auth.check_password(""))

    def test_stored_format_is_salted(self):
        lock_auth.set_password("hunter2")
        stored = lock_auth._PASSWORD_FILE.read_text().strip()
        # New format is "<salt_hex>$<pbkdf2 digest>", never a bare sha256.
        self.assertIn("$", stored)

    def test_legacy_bare_sha256_still_accepted(self):
        import hashlib
        legacy = hashlib.sha256(b"old password").hexdigest()
        lock_auth._PASSWORD_FILE.write_text(legacy)
        self.assertTrue(lock_auth.check_password("old password"))
        self.assertFalse(lock_auth.check_password("nope"))


if __name__ == "__main__":
    unittest.main()
