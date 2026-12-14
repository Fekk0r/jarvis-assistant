import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from core import openwolf_gateway  # noqa: E402
from plugins import openwolf  # noqa: E402


class TestOpenWolf(unittest.TestCase):
    def test_status_is_local_reference_only(self):
        info = openwolf_gateway.status()
        self.assertTrue(info["present"])
        self.assertEqual(info["commit"], "06ed8813efb27ced3523467ef594d64c9caf45a8")
        self.assertFalse(info["network_by_default"])
        self.assertFalse(info["paid_api_configured"])

    def test_search_local_docs(self):
        rows = openwolf_gateway.search("project memory hooks")
        self.assertTrue(rows)
        self.assertTrue(any("openwolf" in row["path"].lower() for row in rows))

    def test_plugin_status_does_not_start_runtime(self):
        result = openwolf.handle("openwolf status", {})
        self.assertTrue(result["success"])
        self.assertIn("no daemon", result["message"])


if __name__ == "__main__":
    unittest.main()
