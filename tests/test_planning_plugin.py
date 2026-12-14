import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from plugins import agent_stack, planning  # noqa: E402


class TestPlanningPlugins(unittest.TestCase):
    def test_architecture_plugin(self):
        result = agent_stack.handle("agent architecture", {})
        self.assertTrue(result["success"])
        self.assertIn("strategy_planning", result["message"])
        self.assertIn("paid APIs", result["message"])

    def test_planning_plugin(self):
        with tempfile.TemporaryDirectory() as directory:
            with patch("config.DATA_DIR", Path(directory)):
                result = planning.handle("add constraint: no paid APIs", {})
                self.assertTrue(result["success"])
                result = planning.handle("show project strategy", {})
                self.assertIn("no paid APIs", result["message"])


if __name__ == "__main__":
    unittest.main()
