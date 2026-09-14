import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))


class TestArchitectureSources(unittest.TestCase):
    def test_all_free_source_snapshots_are_present(self):
        root = Path(__file__).resolve().parent.parent
        manifest = json.loads((root / "vendor" / "ARCHITECTURE_SOURCES.json").read_text(encoding="utf-8"))
        self.assertEqual(len(manifest["projects"]), 79)
        self.assertTrue(all(row["present"] for row in manifest["projects"]))
        self.assertTrue(all(len(row["commit"]) == 40 for row in manifest["projects"]))
        self.assertIn("Obsidian", {row["name"] for row in manifest["excluded"]})
        self.assertIn("Forgejo", {row["name"] for row in manifest["excluded"]})

    def test_snapshots_do_not_include_runtime_installations(self):
        root = Path(__file__).resolve().parent.parent / "vendor" / "architecture"
        self.assertFalse(any(path.name == "node_modules" for path in root.rglob("node_modules")))
        self.assertFalse(any(path.name == ".git" for path in root.rglob(".git")))
        self.assertFalse(any(path.name in {"models", "weights"} for path in root.rglob("*")))


if __name__ == "__main__":
    unittest.main()
