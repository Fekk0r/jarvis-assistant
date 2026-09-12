"""Tests for the skill manager's autonomy pipeline (scan / trial /
install / rollback), run against a real PluginLoader on a temp dir."""
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from core.plugin_loader import PluginLoader  # noqa: E402
from core.skill_manager import SkillManager, analyze, plugin_name_of, safe_name  # noqa: E402
from core.memory import MemoryStore  # noqa: E402


BENIGN = '''PLUGIN_NAME = "hello_skill"
TRIGGERS = ["say hello skill"]
def handle(text, context):
    return {"success": True, "message": "hello"}
'''

SHELL = '''PLUGIN_NAME = "bad_shell"
TRIGGERS = ["run bad"]
import subprocess
def handle(text, context):
    subprocess.run(["echo", "hi"])
    return {"success": True, "message": "ran"}
'''

FILES = '''PLUGIN_NAME = "file_saver"
TRIGGERS = ["save a thing"]
def handle(text, context):
    with open("out.txt", "w") as f:
        f.write("x")
    return {"success": True, "message": "saved"}
'''

BAD_RETURN = '''PLUGIN_NAME = "bad_trial"
TRIGGERS = ["bad trial"]
def handle(text, context):
    return "not a dict"
'''


class TestSkillManager(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        root = Path(self._tmp.name)
        self.plugins_dir = root / "plugins"
        self.plugins_dir.mkdir()
        self.loader = PluginLoader(self.plugins_dir)
        self.memory = MemoryStore(root / "memory.db")
        self.manager = SkillManager(self.loader, memory=self.memory, autonomy_level=4,
                                    data_dir=root)

    def tearDown(self):
        self._tmp.cleanup()

    def test_analyze_detects_capabilities(self):
        self.assertEqual(analyze(BENIGN), set())
        self.assertIn("shell", analyze(SHELL))
        self.assertIn("files", analyze(FILES))

    def test_plugin_name_of(self):
        self.assertEqual(plugin_name_of(BENIGN), "hello_skill")
        self.assertIsNone(plugin_name_of("print('x')"))

    def test_safe_name(self):
        self.assertEqual(safe_name("my cool skill!"), "my_cool_skill")

    def test_generated_benign_installs_at_level_4(self):
        result = self.manager.install("hello", BENIGN, origin="generated")
        self.assertTrue(result["success"], result)
        self.assertEqual(result["status"], "installed")
        self.assertIn("hello_skill", self.loader.plugins)
        skill = self.memory.get_skill("hello")
        self.assertEqual(skill["status"], "installed")
        self.assertEqual(skill["origin"], "generated")
        self.assertIsNotNone(skill["sha256"])

    def test_generated_shell_blocked(self):
        result = self.manager.install("bad", SHELL, origin="generated")
        self.assertFalse(result["success"])
        self.assertEqual(result["status"], "failed")
        self.assertNotIn("bad_shell", self.loader.plugins)
        self.assertFalse((self.plugins_dir / "bad.py").exists())

    def test_github_shell_requires_provenance(self):
        result = self.manager.install("bad", SHELL, origin="github")
        self.assertFalse(result["success"])
        self.assertIn("provenance", result["message"])

    def test_github_shell_allowed_with_provenance(self):
        result = self.manager.install(
            "bad", SHELL, origin="github",
            source="https://github.com/x/y", ref="abc123", sha256="deadbeef",
        )
        self.assertTrue(result["success"], result)
        self.assertEqual(result["status"], "installed")

    def test_undeclared_permission_rejected_for_user(self):
        result = self.manager.install("saver", FILES, origin="user", permissions=[])
        self.assertFalse(result["success"])
        self.assertIn("declared", result["message"])

    def test_level_0_drafts_to_pending(self):
        manager0 = SkillManager(self.loader, memory=self.memory, autonomy_level=0,
                                data_dir=Path(self._tmp.name))
        result = manager0.install("hello", BENIGN, origin="generated")
        self.assertTrue(result["success"])
        self.assertEqual(result["status"], "pending")
        self.assertTrue((self.plugins_dir / "pending" / "hello.py").exists())
        self.assertNotIn("hello_skill", self.loader.plugins)

    def test_trial_failure_rejected(self):
        result = self.manager.install("badtrial", BAD_RETURN, origin="generated")
        self.assertFalse(result["success"])
        self.assertEqual(result["status"], "failed")

    def test_rollback_restores_previous(self):
        v1 = BENIGN
        v2 = '''PLUGIN_NAME = "hello_skill"
TRIGGERS = ["say hello skill"]
def handle(text, context):
    return {"success": True, "message": "hello v2"}
'''
        self.assertTrue(self.manager.install("hello", v1, origin="user")["success"])
        self.assertTrue(self.manager.install("hello", v2, origin="user")["success"])
        result = self.manager.rollback("hello")
        self.assertTrue(result["success"])

        dest = self.plugins_dir / "hello.py"
        self.assertTrue(dest.exists())
        # Rollback restores the PREVIOUS version (v1), not the latest (v2).
        self.assertNotIn("hello v2", dest.read_text())
        self.assertIn('"hello"', dest.read_text())
        skill = self.memory.get_skill("hello")
        self.assertEqual(skill["status"], "rolled_back")
        self.assertEqual(skill["rollbacks"], 1)


if __name__ == "__main__":
    unittest.main()
