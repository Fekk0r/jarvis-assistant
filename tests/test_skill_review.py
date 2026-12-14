"""Tests for the ECC-style fresh-context self-review gate in the skill
pipeline: a second LLM pass that can block a non-user skill before it
runs."""
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from core.plugin_loader import PluginLoader  # noqa: E402
from core.skill_manager import SkillManager  # noqa: E402
from core.memory import MemoryStore  # noqa: E402


BENIGN = '''PLUGIN_NAME = "hello_skill"
TRIGGERS = ["say hello skill"]
def handle(text, context):
    return {"success": True, "message": "hello"}
'''


class TestSkillReview(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        root = Path(self._tmp.name)
        self.plugins_dir = root / "plugins"
        self.plugins_dir.mkdir()
        self.loader = PluginLoader(self.plugins_dir)
        self.memory = MemoryStore(root / "memory.db")
        self.root = root

    def tearDown(self):
        self._tmp.cleanup()

    def _manager(self, reviewer):
        return SkillManager(self.loader, memory=self.memory, autonomy_level=4,
                            data_dir=self.root, reviewer=reviewer)

    def test_review_rejection_blocks_install(self):
        manager = self._manager(lambda code, description=None: {"ok": False, "issues": "uses eval"})
        result = manager.install("hello", BENIGN, origin="generated")
        self.assertFalse(result["success"])
        self.assertEqual(result["status"], "failed")
        self.assertIn("self-review", result["message"])
        self.assertNotIn("hello_skill", self.loader.plugins)

    def test_review_approval_allows_install(self):
        manager = self._manager(lambda code, description=None: {"ok": True, "issues": ""})
        result = manager.install("hello", BENIGN, origin="generated")
        self.assertTrue(result["success"], result)
        self.assertEqual(result["status"], "installed")

    def test_review_unavailable_proceeds(self):
        # reviewer returns None (LLM down) -> technical review is a layer,
        # not a wall.
        manager = self._manager(lambda code, description=None: None)
        result = manager.install("hello", BENIGN, origin="generated")
        self.assertTrue(result["success"], result)

    def test_user_origin_skips_review(self):
        manager = self._manager(lambda code, description=None: {"ok": False, "issues": "nope"})
        result = manager.install("hello", BENIGN, origin="user")
        self.assertTrue(result["success"], result)
        self.assertEqual(result["status"], "installed")

    def test_no_reviewer_no_gate(self):
        manager = self._manager(None)
        result = manager.install("hello", BENIGN, origin="generated")
        self.assertTrue(result["success"], result)

    def test_review_not_run_at_low_autonomy(self):
        calls = []
        def reviewer(code, description=None):
            calls.append(1)
            return {"ok": False, "issues": "x"}
        low = SkillManager(self.loader, memory=self.memory, autonomy_level=1,
                           data_dir=self.root, reviewer=reviewer)
        result = low.install("hello", BENIGN, origin="generated")
        self.assertTrue(result["success"], result)  # pending, not rejected
        self.assertEqual(calls, [])  # review only runs at level >= 2


if __name__ == "__main__":
    unittest.main()
