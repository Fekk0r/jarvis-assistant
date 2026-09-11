"""Regression tests for the rule-based intent parser, focused on the
whole-word matching fixes (substrings like "hey"/"date"/"ram"/"mute"
must not leak into unrelated commands)."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from core.intent_parser import parse_command  # noqa: E402


class TestParser(unittest.TestCase):
    def test_greet_hey_is_whole_word(self):
        self.assertEqual(parse_command("hey")["intent"], "greet")
        self.assertEqual(parse_command("hey there")["intent"], "greet")
        # "they" contains "hey" but is not a greeting.
        self.assertNotEqual(parse_command("they left the building")["intent"], "greet")

    def test_date_is_whole_word(self):
        self.assertEqual(parse_command("what is the date")["intent"], "date")
        # "update" contains "date" but is not a date query.
        self.assertNotEqual(parse_command("update chrome")["intent"], "date")
        self.assertNotEqual(parse_command("please update the file")["intent"], "date")

    def test_ram_is_whole_word(self):
        self.assertEqual(parse_command("how much ram do i have")["intent"], "stats")
        # "program" contains "ram" but is not a stats query.
        self.assertNotEqual(parse_command("open program")["intent"], "stats")
        self.assertNotEqual(parse_command("camera is broken")["intent"], "stats")

    def test_mute_is_whole_word(self):
        self.assertEqual(parse_command("mute volume")["intent"], "mute")
        # "commute" contains "mute" but is not a volume command.
        self.assertNotEqual(parse_command("commute to work")["intent"], "mute")

    def test_shutdown(self):
        self.assertEqual(parse_command("shut down the pc")["intent"], "shutdown")
        self.assertEqual(parse_command("restart the computer")["intent"], "restart")

    def test_window(self):
        result = parse_command("minimize chrome")
        self.assertEqual(result["intent"], "window")
        self.assertEqual(result["arg"], {"action": "minimize", "target": "chrome"})

    def test_open_url(self):
        result = parse_command("open https://example.com")
        self.assertEqual(result["intent"], "open_url")
        self.assertEqual(result["arg"], "https://example.com")

    def test_search(self):
        result = parse_command("search for weather in milan")
        self.assertEqual(result["intent"], "search")
        self.assertEqual(result["arg"], "weather in milan")

    def test_plugin_trigger_wins(self):
        result = parse_command("tell me a joke", plugin_triggers=[("tell me a joke", "jokes")])
        self.assertEqual(result["intent"], "plugin")
        self.assertEqual(result["plugin"], "jokes")


if __name__ == "__main__":
    unittest.main()
