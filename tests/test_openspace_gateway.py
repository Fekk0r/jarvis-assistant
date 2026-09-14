import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from core import openspace_gateway  # noqa: E402


class TestOpenSpaceGateway(unittest.TestCase):
    def test_source_is_present(self):
        report = openspace_gateway.doctor()
        self.assertTrue(report["source_ok"])
        self.assertTrue(report["local_search_ready"])
        self.assertEqual(report["cloud_mode"], "off")

    def test_bundled_skill_search(self):
        results = openspace_gateway.search("remember")
        self.assertTrue(results)
        self.assertTrue(any(row["source"] == "bundled" for row in results))

    def test_empty_query_is_safe(self):
        self.assertEqual(openspace_gateway.search(""), [])

    def test_mcp_command_is_not_started(self):
        command = openspace_gateway.mcp_command()
        self.assertEqual(command[0], sys.executable)
        self.assertIn("openspace.entrypoints.mcp.server", command)


if __name__ == "__main__":
    unittest.main()
