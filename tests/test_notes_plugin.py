"""Tests for the notes plugin, loaded the same way PluginLoader does
(so these exercise the real file, not a copy) but with NOTES_FILE
pointed at a temp file."""
import importlib.util
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))


def load_notes_module():
    path = REPO_ROOT / "plugins" / "notes.py"
    spec = importlib.util.spec_from_file_location("notes_plugin_test", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class TestNotesPlugin(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.mod = load_notes_module()
        self._orig_notes_file = self.mod.NOTES_FILE
        self.mod.NOTES_FILE = Path(self._tmp.name) / "notes.txt"

    def tearDown(self):
        self.mod.NOTES_FILE = self._orig_notes_file
        self._tmp.cleanup()

    def call(self, text):
        return self.mod.handle(text, {})

    def test_required_interface(self):
        self.assertEqual(self.mod.PLUGIN_NAME, "notes")
        self.assertIsInstance(self.mod.TRIGGERS, list)
        self.assertTrue(callable(self.mod.handle))

    def test_take_and_read_note(self):
        result = self.call("take a note: buy milk")
        self.assertTrue(result["success"])
        self.assertIn("buy milk", result["message"])

        read = self.call("read my notes")
        self.assertTrue(read["success"])
        self.assertIn("buy milk", read["message"])

    def test_empty_note_rejected(self):
        result = self.call("take a note")
        self.assertFalse(result["success"])

    def test_no_notes_yet(self):
        result = self.call("show my notes")
        self.assertTrue(result["success"])
        self.assertIn("no notes yet", result["message"])

    def test_clear_notes(self):
        self.call("note down: first")
        self.call("note down: second")
        self.assertTrue(self.mod.NOTES_FILE.exists())

        result = self.call("clear notes")
        self.assertTrue(result["success"])
        self.assertFalse(self.mod.NOTES_FILE.exists())

    def test_note_down_marker(self):
        result = self.call("note down the wifi password is hunter2")
        self.assertTrue(result["success"])
        self.assertIn("wifi password is hunter2", result["message"])

    def test_note_containing_read_word_still_adds(self):
        # Regression: a note that happens to contain "read" must be
        # saved, not misrouted to the read-notes branch.
        result = self.call("take a note: remember to read the report")
        self.assertTrue(result["success"])
        self.assertIn("remember to read the report", result["message"])

        read = self.call("read my notes")
        self.assertIn("remember to read the report", read["message"])

    def test_note_containing_list_word_still_adds(self):
        # Regression: a note containing "list" must be saved, not
        # misrouted to the list-notes branch.
        result = self.call("note down: buy groceries list")
        self.assertTrue(result["success"])
        self.assertIn("buy groceries list", result["message"])

    def test_read_requires_notes_phrase(self):
        # "read" alone (without "my notes" / "the notes") is not a read
        # command; with no add marker it should not silently add either.
        result = self.call("read the newspaper")
        self.assertFalse(result["success"])


if __name__ == "__main__":
    unittest.main()
