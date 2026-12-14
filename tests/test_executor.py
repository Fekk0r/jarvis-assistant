"""End-to-end wiring tests: parser intent -> executor handler, using the
real (dependency-free) memory + reminders + skill manager stack. Guards
against the intent-name / handler-name mismatches that are easy to miss
when adding new commands."""
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import config  # noqa: E402
from core.memory import MemoryStore  # noqa: E402
from core.reminders import ReminderManager  # noqa: E402
from core.plugin_loader import PluginLoader  # noqa: E402
from core.skill_manager import SkillManager  # noqa: E402
from core.action_executor import ActionExecutor  # noqa: E402
from core.intent_parser import parse_command  # noqa: E402
import core.llm_reasoner as llm_reasoner  # noqa: E402


class TestExecutorWiring(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        root = Path(self._tmp.name)
        plugins = root / "plugins"
        plugins.mkdir()
        self.mem = MemoryStore(root / "m.db")
        self.loader = PluginLoader(plugins)
        self.sm = SkillManager(self.loader, memory=self.mem, autonomy_level=4)
        self.reminders = ReminderManager(self.mem)
        self.ex = ActionExecutor(
            data_dir=root, apps={}, file_index=None, plugin_loader=self.loader,
            llm_reasoner=llm_reasoner, config=config,
            memory=self.mem, skill_manager=self.sm, reminders=self.reminders,
        )

    def tearDown(self):
        self.reminders.stop()
        self._tmp.cleanup()

    def _cmd(self, text, user="alice"):
        intent = parse_command(text, plugin_triggers=self.loader.triggers())
        return self.ex.execute(intent, user)

    def test_dangerous_actions_are_autonomous_at_level_four(self):
        original = self.ex._do_shutdown
        try:
            self.ex._do_shutdown = lambda arg, user, data: {"success": True, "message": "shutdown scheduled"}
            result = self.ex.execute({"intent": "shutdown", "arg": "now"}, user="alice")
            self.assertTrue(result["success"])
            self.assertNotIn("needs_confirmation", result)
        finally:
            self.ex._do_shutdown = original

    def test_memory_fact_roundtrip(self):
        self.assertTrue(self._cmd("remember the wifi password is hunter2")["success"])
        out = self._cmd("what is the wifi password")
        self.assertTrue(out["success"])
        self.assertIn("hunter2", out["message"])
        self.assertTrue(self._cmd("forget the wifi password")["success"])
        self.assertIn("don't have anything", self._cmd("what is the wifi password")["message"])

    def test_reminder_flow(self):
        self.assertTrue(self._cmd("remind me to call mom in 10 minutes")["success"])
        listed = self._cmd("list reminders")
        self.assertIn("call mom", listed["message"])
        self.assertTrue(self._cmd("cancel reminder call mom")["success"])
        self.assertEqual(self.mem.list_reminders(), [])

    def test_timer_flow(self):
        self.assertTrue(self._cmd("set a timer for 5 minutes")["success"])
        listed = self._cmd("list reminders")
        self.assertIn("Timer", listed["message"])

    def test_recall_missing_is_friendly(self):
        out = self._cmd("what is the wifi password")
        self.assertTrue(out["success"])
        self.assertIn("don't have anything", out["message"])

    def test_recall_uses_semantic_search(self):
        # A synonym-folding embedder so "wifi" and "network" cluster.
        class SynonymEmbedder:
            def __init__(self):
                self.syn = {"wifi": "network", "network": "network",
                            "password": "password", "passcode": "password"}
            def _tokens(self, text):
                out = set()
                for word in text.lower().split():
                    out.add(self.syn.get(word, word))
                return out
            def embed(self, text):
                toks = self._tokens(text)
                return [1.0 if "network" in toks else 0.0,
                        1.0 if "password" in toks else 0.0]

        self.mem.embedder = SynonymEmbedder()
        self.mem.remember_fact("network password", "hunter2")
        out = self._cmd("what is the wifi password")
        self.assertTrue(out["success"])
        self.assertIn("hunter2", out["message"])

    def test_doctor_and_reindex(self):
        out = self._cmd("run diagnostics")
        self.assertTrue(out["success"])
        self.assertIn("Diagnostics:", out["message"])

        # Reindex spawns a background thread and returns immediately.
        self.ex.knowledge = None
        out = self._cmd("reindex my files")
        self.assertFalse(out["success"])  # knowledge unavailable -> friendly
        self.assertIn("isn't available", out["message"])

    def test_schedule_remind_becomes_notify(self):
        import config
        from core.automation import AutomationManager
        auto = AutomationManager(self.mem, runner=lambda i: None, dangerous=config.DANGEROUS_INTENTS)
        self.ex.automation = auto
        result = self.ex.execute(
            {"intent": "schedule", "arg": "every day at 9pm remind me to stretch"}, user="alice")
        self.assertTrue(result["success"], result)
        schedules = self.mem.list_schedules()
        self.assertEqual(len(schedules), 1)
        self.assertEqual(schedules[0]["intent_data"]["intent"], "notify")
        self.assertIn("stretch", schedules[0]["intent_data"]["arg"])

    def test_notify_handler(self):
        result = self.ex.execute({"intent": "notify", "arg": "stretch"}, user=None)
        self.assertTrue(result["success"])
        self.assertEqual(result["message"], "stretch")

    def test_plugin_with_shell_requires_auth(self):
        # The real loader has no shell-using plugin, so simulate via the
        # manager installing one (as a 'user' plugin), then exercise the
        # gate with no authenticated user.
        code = ('PLUGIN_NAME = "power"\nTRIGGERS = ["do power"]\n'
                'import subprocess\ndef handle(text, context):\n'
                '    return {"success": True, "message": "ok"}\n')
        self.sm.install("power", code, origin="user")
        intent = parse_command("do power", plugin_triggers=self.loader.triggers())
        result = self.ex.execute(intent, user=None)
        self.assertFalse(result["success"])
        self.assertIn("Face authentication required", result["message"])
        result = self.ex.execute(intent, user="alice")
        self.assertTrue(result["success"])


if __name__ == "__main__":
    unittest.main()
