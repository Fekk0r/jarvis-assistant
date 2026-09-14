import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from plugins import openspace  # noqa: E402


class TestOpenSpacePlugin(unittest.TestCase):
    def test_status(self):
        with patch("core.openspace_gateway.doctor", return_value={
            "path": "vendor/OpenSpace",
            "local_search_ready": True,
            "full_runtime_ready": False,
            "python": "3.11.0",
            "missing_dependencies": ["mcp"],
        }):
            result = openspace.handle("openspace status", {})
        self.assertTrue(result["success"])
        self.assertIn("Cloud mode: off", result["message"])
        self.assertIn("mcp", result["message"])

    def test_search(self):
        with patch("core.openspace_gateway.search", return_value=[{
            "name": "remember",
            "description": "remember facts",
            "path": "/tmp/SKILL.md",
        }]):
            result = openspace.handle("search openspace skills for memory", {})
        self.assertTrue(result["success"])
        self.assertIn("remember", result["message"])


if __name__ == "__main__":
    unittest.main()
