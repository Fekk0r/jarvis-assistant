"""Tests for core.vendor -- the vendored third-party code from GitHub."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from core import vendor  # noqa: E402


class TestVendor(unittest.TestCase):
    def test_vendor_dir_exists(self):
        self.assertTrue(vendor.VENDOR_DIR.is_dir())

    def test_repos_vendored(self):
        for name in ("Scrapling", "TencentDB-Agent-Memory", "ponytail",
                     "Agent-Reach", "firecrawl", "firecrawl-py", "voicebox",
                     "openwork", "OpenSpace", "reef", "agency-agents",
                     "codebase-memory-mcp", "orca", "OpenMontage"):
            self.assertTrue((vendor.VENDOR_DIR / name).is_dir(), name)

    def test_ensure_vendor_path_adds_to_sys_path(self):
        vendor.ensure_vendor_path("Scrapling")
        self.assertIn(str(vendor.VENDOR_DIR / "Scrapling"), sys.path)

    def test_ensure_scrapling(self):
        path = vendor.ensure_scrapling()
        self.assertTrue(path.is_dir())
        # The vendored package source should be importable by name.
        self.assertTrue((path / "scrapling").is_dir())

    def test_ensure_agent_reach(self):
        path = vendor.ensure_agent_reach()
        self.assertTrue((path / "agent_reach").is_dir())

    def test_ensure_firecrawl_sdk(self):
        path = vendor.ensure_firecrawl_sdk()
        self.assertTrue((path / "firecrawl").is_dir())

    def test_ensure_openspace(self):
        path = vendor.ensure_openspace()
        self.assertTrue((path / "openspace").is_dir())

    def test_ensure_agent_ecosystem(self):
        roots = vendor.ensure_agent_ecosystem()
        self.assertEqual(set(roots), {
            "reef", "agency-agents", "codebase-memory-mcp", "orca", "OpenMontage",
        })

    def test_ensure_openwolf(self):
        path = vendor.ensure_openwolf()
        self.assertTrue((path / "package.json").is_file())
        self.assertFalse((path / "node_modules").exists())

    def test_vendored_filters_missing(self):
        paths = vendor.vendored("Scrapling", "does-not-exist")
        self.assertEqual(len(paths), 1)


if __name__ == "__main__":
    unittest.main()
