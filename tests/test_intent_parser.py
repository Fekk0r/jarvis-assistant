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

    def test_remember_fact(self):
        result = parse_command("remember the wifi password is hunter2")
        self.assertEqual(result["intent"], "remember_fact")
        self.assertEqual(result["arg"], "the wifi password is hunter2")

    def test_recall_fact(self):
        self.assertEqual(parse_command("what is the wifi password")["intent"], "recall_fact")
        self.assertEqual(parse_command("what's my city")["intent"], "recall_fact")

    def test_forget_fact(self):
        self.assertEqual(parse_command("forget the wifi password")["intent"], "forget_fact")

    def test_recent_episodes(self):
        self.assertEqual(parse_command("what did we do")["intent"], "recent_episodes")

    def test_read_screen_wins_over_recall(self):
        self.assertEqual(parse_command("what's on my screen")["intent"], "read_screen")

    def test_list_skills(self):
        self.assertEqual(parse_command("list skills")["intent"], "list_skills")

    def test_identity_still_wins_over_recall(self):
        # "what are you" must stay identity, not become a recall query.
        self.assertEqual(parse_command("what are you")["intent"], "identity")

    def test_what_are_your_skills_is_list_skills(self):
        # "what are your skills" must NOT be treated as identity
        # ("what are you" is a substring of "your").
        self.assertEqual(parse_command("what are your skills")["intent"], "list_skills")

    def test_schedule_intent(self):
        self.assertEqual(parse_command("every weekday at 8am open my calendar")["intent"], "schedule")
        self.assertEqual(parse_command("every 30 minutes check my mail")["intent"], "schedule")

    def test_list_and_cancel_schedules(self):
        self.assertEqual(parse_command("list schedules")["intent"], "list_schedules")
        self.assertEqual(parse_command("cancel schedule 3")["intent"], "cancel_schedule")

    def test_ask_documents(self):
        self.assertEqual(parse_command("search my files for lease")["intent"], "ask_documents")
        result = parse_command("what does my lease say about pets")
        self.assertEqual(result["intent"], "ask_documents")
        self.assertIn("pets", result["arg"])

    def test_ask_documents_wins_over_web_search(self):
        # "search my files for X" must not fall through to web search.
        self.assertEqual(parse_command("search my files for budget")["intent"], "ask_documents")

    def test_evolution_intents(self):
        self.assertEqual(parse_command("analyze my activity")["intent"], "analyze_activity")
        self.assertEqual(parse_command("any suggestions")["intent"], "list_suggestions")
        self.assertEqual(parse_command("what patterns do you see")["intent"], "analyze_activity")

    def test_everything_else_not_schedule(self):
        # "everything is fine" is not a schedule (no recognized keyword).
        self.assertNotEqual(parse_command("everything is fine")["intent"], "schedule")


if __name__ == "__main__":
    unittest.main()
