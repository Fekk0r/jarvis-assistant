"""Tests for the self-evolution engine (pattern detection, suggestions,
and the background skill-authoring path with a stub LLM)."""
import sys
import tempfile
import time
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from core.evolution import EvolutionEngine, NOISE_CATEGORIES  # noqa: E402
from core.memory import MemoryStore  # noqa: E402

BENIGN = '''PLUGIN_NAME = "auto_skill"
TRIGGERS = ["do the auto thing"]
def handle(text, context):
    return {"success": True, "message": "done"}
'''


class FakeLLM:
    def __init__(self):
        self.calls = []

    def generate_plugin(self, description, template):
        self.calls.append(description)
        return BENIGN


class FakeSkillManager:
    def __init__(self):
        self.installed = []

    def install(self, name, code, origin="generated"):
        self.installed.append((name, origin))
        return {"success": True, "status": "installed", "message": "ok"}


class TestEvolution(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.mem = MemoryStore(Path(self._tmp.name) / "m.db")

    def tearDown(self):
        self._tmp.cleanup()

    def _engine(self, llm=None, auto=True, on_notify=None):
        return EvolutionEngine(self.mem, llm=llm, skill_manager=FakeSkillManager(),
                               enabled=True, threshold=3, auto_install=auto,
                               on_notify=on_notify)

    def test_patterns_filters_noise(self):
        for cat in NOISE_CATEGORIES:
            for _ in range(10):
                self.mem.log_episode("x", category=cat)
        self.mem.log_episode("trim video", category="media")
        self.mem.log_episode("trim video", category="media")
        self.mem.log_episode("trim video", category="media")
        self.mem.log_episode("trim video", category="media")
        patterns = self._engine().patterns()
        self.assertEqual(patterns, [("media", 4)])

    def test_propose_creates_suggestion(self):
        for _ in range(4):
            self.mem.log_episode("cut clip", category="media")
        engine = self._engine()
        created = engine.propose()
        self.assertEqual(created, 1)
        suggestions = self.mem.list_suggestions()
        self.assertTrue(any("media" in s["text"] for s in suggestions))

    def test_maybe_evolve_authors_skill(self):
        engine = self._engine(llm=FakeLLM(), auto=True)
        skill_manager = engine.skill_manager
        for _ in range(3):
            self.mem.log_episode("cut clip", category="media")
            engine.maybe_evolve("media", "cut clip")
        # Authoring is on a daemon thread; wait for it.
        deadline = time.time() + 15
        while time.time() < deadline and not skill_manager.installed:
            time.sleep(0.05)
        self.assertTrue(skill_manager.installed)
        name, origin = skill_manager.installed[0]
        self.assertTrue(name.startswith("auto_"))
        self.assertEqual(origin, "generated")

    def test_maybe_evolve_no_llm_only_suggests(self):
        engine = self._engine(llm=None, auto=True)
        for _ in range(3):
            self.mem.log_episode("cut clip", category="media")
            engine.maybe_evolve("media", "cut clip")
        suggestions = self.mem.list_suggestions()
        self.assertTrue(any("media" in s["text"] for s in suggestions))
        # No authoring attempted without an LLM.
        self.assertEqual(engine.skill_manager.installed, [])

    def test_on_notify_called_after_authoring(self):
        notified = []
        engine = self._engine(llm=FakeLLM(), auto=True, on_notify=notified.append)
        for _ in range(3):
            self.mem.log_episode("cut clip", category="media")
            engine.maybe_evolve("media", "cut clip")
        deadline = time.time() + 15
        while time.time() < deadline and not engine.skill_manager.installed:
            time.sleep(0.05)
        self.assertTrue(notified)
        self.assertTrue(any("new skill" in n for n in notified))

    def test_below_threshold_no_suggestion(self):
        self.mem.log_episode("cut clip", category="media")
        self.mem.log_episode("cut clip", category="media")
        engine = self._engine()
        self.assertEqual(engine.propose(), 0)


if __name__ == "__main__":
    unittest.main()
