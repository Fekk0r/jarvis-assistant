"""Tests for the dangerous-action confirmation matcher, including the
wake-word normalization that makes spoken confirmations work."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from core.confirmation import is_affirm, is_deny, strip_wake_word  # noqa: E402


class TestStripWakeWord(unittest.TestCase):
    def test_strips_wake_word(self):
        self.assertEqual(strip_wake_word("jarvis confirm"), "confirm")
        self.assertEqual(strip_wake_word("JARVIS confirm"), "confirm")
        self.assertEqual(strip_wake_word("confirm"), "confirm")

    def test_without_wake_word_unchanged(self):
        self.assertEqual(strip_wake_word("  yes  "), "yes")


class TestAffirm(unittest.TestCase):
    def test_typed(self):
        for word in ("yes", "yep", "yeah", "confirm", "proceed", "do it", "go ahead", "ok", "okay", "sure"):
            self.assertTrue(is_affirm(word), word)

    def test_voice_with_wake_word(self):
        self.assertTrue(is_affirm("jarvis confirm"))
        self.assertTrue(is_affirm("jarvis yes"))
        self.assertTrue(is_affirm("jarvis do it"))

    def test_punctuation(self):
        self.assertTrue(is_affirm("confirm."))
        self.assertTrue(is_affirm("confirm!"))
        self.assertTrue(is_affirm("confirm?"))

    def test_case_insensitive(self):
        self.assertTrue(is_affirm("YES"))
        self.assertTrue(is_affirm("Confirm"))

    def test_longer_sentence_is_not_confirmation(self):
        self.assertFalse(is_affirm("yes, tell me a joke"))
        self.assertFalse(is_affirm("yes please confirm the report"))
        self.assertFalse(is_affirm("jarvis yes, tell me a joke"))
        self.assertFalse(is_affirm(""))

    def test_unrelated_text_is_not_confirmation(self):
        self.assertFalse(is_affirm("open notepad"))
        self.assertFalse(is_affirm("what time is it"))


class TestDeny(unittest.TestCase):
    def test_typed(self):
        for word in ("no", "nope", "cancel", "stop", "abort", "never mind"):
            self.assertTrue(is_deny(word), word)

    def test_voice_with_wake_word(self):
        self.assertTrue(is_deny("jarvis cancel"))
        self.assertTrue(is_deny("jarvis no"))
        self.assertTrue(is_deny("jarvis stop"))

    def test_longer_sentence_is_not_cancellation(self):
        self.assertFalse(is_deny("no problem, open notepad"))
        self.assertFalse(is_deny("cancel my gym membership"))
        self.assertFalse(is_deny("jarvis no problem"))
        self.assertFalse(is_deny(""))


if __name__ == "__main__":
    unittest.main()
