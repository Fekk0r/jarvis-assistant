import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from plugins import agent_ecosystem  # noqa: E402


class TestAgentEcosystemPlugin(unittest.TestCase):
    def test_status(self):
        with patch("core.agent_ecosystem.status", return_value={
            "projects": {
                "reef": {"present": True, "license": "AGPL-3.0-or-later"},
            },
            "skill_files": 5,
            "codebase_memory_command": "",
            "node": "",
            "ffmpeg": "",
        }):
            result = agent_ecosystem.handle("agent ecosystem status", {})
        self.assertTrue(result["success"])
        self.assertIn("reef: present", result["message"])

    def test_search(self):
        with patch("core.agent_ecosystem.search", return_value=[{
            "repo": "agency-agents",
            "name": "backend-architect",
            "snippet": "API architecture",
            "path": "/tmp/backend.md",
        }]):
            result = agent_ecosystem.handle("search agent skills for APIs", {})
        self.assertTrue(result["success"])
        self.assertIn("backend-architect", result["message"])


if __name__ == "__main__":
    unittest.main()
