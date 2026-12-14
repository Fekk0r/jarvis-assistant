"""Tests for core.ponytail -- the vendored 'lazy senior dev' ruleset
loaded from vendor/ponytail and injected into the self-coding loop."""
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import config  # noqa: E402
from core import ponytail  # noqa: E402


class TestPonytail(unittest.TestCase):
    def test_ruleset_loads_from_vendored_repo(self):
        ruleset = ponytail.load_ruleset()
        self.assertIn("lazy senior dev", ruleset.lower())
        self.assertIn("YAGNI", ruleset)

    def test_minimalism_instruction_includes_ladder(self):
        instruction = ponytail.minimalism_instruction().lower()
        self.assertIn("rung", instruction)
        self.assertIn("ladder", instruction)
        self.assertIn("standard library", instruction)

    def test_disabled_returns_empty(self):
        with mock.patch.object(config, "PONYTAIL_ENABLED", False):
            self.assertEqual(ponytail.minimalism_instruction(), "")

    def test_generate_plugin_prompt_includes_discipline(self):
        # When enabled, the code-generation prompt must carry the ladder.
        import core.llm_reasoner as llm
        captured = {}
        def fake_chat(messages, **kw):
            captured["system"] = messages[0]["content"]
            return "PLUGIN_NAME = 'x'\nTRIGGERS = ['x']\ndef handle(t, c):\n    return {'success': True, 'message': 'x'}\n"
        with mock.patch.object(config, "PONYTAIL_ENABLED", True), \
             mock.patch.object(llm, "_chat", side_effect=fake_chat):
            llm.generate_plugin("do nothing", "PLUGIN_NAME = 'x'")
        self.assertIn("lazy senior dev", captured["system"].lower())


if __name__ == "__main__":
    unittest.main()
