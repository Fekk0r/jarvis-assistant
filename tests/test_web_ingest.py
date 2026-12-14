"""Tests for URL ingestion into the RAG corpus (Crawl4AI -> chunks) and
the KnowledgeBase.add_document helper."""
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import config  # noqa: E402
from core.memory import MemoryStore  # noqa: E402
from core.knowledge import KnowledgeBase  # noqa: E402
from core.plugin_loader import PluginLoader  # noqa: E402
from core.skill_manager import SkillManager  # noqa: E402
from core.action_executor import ActionExecutor  # noqa: E402
from core.intent_parser import parse_command  # noqa: E402
import core.llm_reasoner as llm_reasoner  # noqa: E402


class TestAddDocument(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        root = Path(self._tmp.name)
        self.mem = MemoryStore(root / "m.db")
        self.kb = KnowledgeBase([root / "docs"], self.mem, chunk_size=200)

    def tearDown(self):
        self._tmp.cleanup()

    def test_add_document_chunks_and_counts(self):
        text = "A long enough paragraph. " * 40
        n = self.kb.add_document("https://example.com/article", text)
        self.assertGreater(n, 0)
        self.assertEqual(self.kb.count(), 1)

    def test_add_document_is_queryable(self):
        self.kb.add_document("https://example.com/wifi", "The wifi password is hunter2 today.")
        results = self.kb.query("wifi password", top_k=1)
        self.assertTrue(results)
        self.assertIn("hunter2", results[0][0])
        self.assertEqual(results[0][1], "https://example.com/wifi")

    def test_add_document_empty(self):
        self.assertEqual(self.kb.add_document("https://example.com/empty", "   "), 0)


class TestIngestIntent(unittest.TestCase):
    def test_parse_ingest_url(self):
        self.assertEqual(
            parse_command("ingest https://en.wikipedia.org/wiki/Mistral"),
            {"intent": "ingest_url", "arg": "https://en.wikipedia.org/wiki/Mistral"},
        )

    def test_parse_ingest_variants(self):
        self.assertEqual(
            parse_command("add to my files https://example.com/doc"),
            {"intent": "ingest_url", "arg": "https://example.com/doc"},
        )


class TestIngestExecutor(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        root = Path(self._tmp.name)
        plugins = root / "plugins"
        plugins.mkdir()
        self.mem = MemoryStore(root / "m.db")
        self.loader = PluginLoader(plugins)
        self.sm = SkillManager(self.loader, memory=self.mem, autonomy_level=4)
        self.kb = KnowledgeBase([root / "docs"], self.mem, chunk_size=200)
        self.ex = ActionExecutor(
            data_dir=root, apps={}, file_index=None, plugin_loader=self.loader,
            llm_reasoner=llm_reasoner, config=config,
            memory=self.mem, skill_manager=self.sm,
        )
        self.ex.knowledge = self.kb

    def tearDown(self):
        self._tmp.cleanup()

    def test_ingest_url_crawls_and_indexes(self):
        with mock.patch("core.web.crawl", return_value="# Doc\n\nThe wifi password is hunter2."):
            result = self.ex._do_ingest_url("https://example.com/doc", "alice", {})
        self.assertTrue(result["success"], result)
        self.assertIn("Ingested", result["message"])
        results = self.kb.query("wifi password", top_k=1)
        self.assertTrue(results)

    def test_ingest_non_http_rejected(self):
        result = self.ex._do_ingest_url("not a url", "alice", {})
        self.assertFalse(result["success"])
        self.assertIn("URL", result["message"])

    def test_ingest_fetch_failure(self):
        with mock.patch("core.web.crawl", return_value=None):
            result = self.ex._do_ingest_url("https://example.com/doc", "alice", {})
        self.assertFalse(result["success"])


if __name__ == "__main__":
    unittest.main()
