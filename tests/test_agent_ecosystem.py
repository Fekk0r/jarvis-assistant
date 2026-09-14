import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from core import agent_ecosystem  # noqa: E402


class TestAgentEcosystem(unittest.TestCase):
    def test_all_cloned_sources_present(self):
        report = agent_ecosystem.status()
        self.assertTrue(report["all_present"])
        self.assertEqual(set(report["projects"]), {
            "reef", "agency-agents", "codebase-memory-mcp", "orca", "openmontage",
        })

    def test_search_finds_agency_persona(self):
        results = agent_ecosystem.search("backend architect")
        self.assertTrue(results)
        self.assertTrue(any(row["repo"] == "agency-agents" for row in results))

    def test_search_finds_openmontage_pipeline(self):
        results = agent_ecosystem.search("video pipeline")
        self.assertTrue(results)
        self.assertTrue(any(row["repo"] == "openmontage" for row in results))

    def test_mcp_targets_are_descriptive_only(self):
        targets = agent_ecosystem.mcp_targets()
        self.assertEqual(targets["reef"]["transport"], "streamable-http")
        self.assertFalse(targets["codebase-memory-mcp"]["requires_auth"])


if __name__ == "__main__":
    unittest.main()
