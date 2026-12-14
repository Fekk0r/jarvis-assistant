"""Tests for the RAG knowledge base (chunking, extraction, indexing,
semantic + keyword retrieval)."""
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from core.knowledge import KnowledgeBase, chunk_text, extract_text  # noqa: E402
from core.memory import MemoryStore  # noqa: E402


class FakeEmbedder:
    def embed(self, text):
        t = text.lower()
        return [
            1.0 if "pets" in t else 0.0,
            1.0 if "lease" in t else 0.0,
            1.0 if "wifi" in t else 0.0,
        ]


class TestChunking(unittest.TestCase):
    def test_small_text_single_chunk(self):
        chunks = chunk_text("hello world", size=1200)
        self.assertEqual(len(chunks), 1)
        self.assertEqual(chunks[0], "hello world")

    def test_paragraph_split(self):
        text = "\n\n".join(["para one", "para two", "para three"])
        chunks = chunk_text(text, size=20)
        self.assertGreater(len(chunks), 1)

    def test_no_empty_chunks(self):
        chunks = chunk_text("\n\n\n   \n\n", size=100)
        self.assertEqual(chunks, [])


class TestExtract(unittest.TestCase):
    def test_txt(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "notes.txt"
            p.write_text("The lease says pets are allowed with a deposit.")
            self.assertIn("pets are allowed", extract_text(p))

    def test_markdown(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "readme.md"
            p.write_text("# Title\nSome body text.")
            self.assertIn("body text", extract_text(p))

    def test_unsupported_returns_none(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "movie.mp4"
            p.write_bytes(b"\x00\x01\x02")
            self.assertIsNone(extract_text(p))


class TestKnowledgeBase(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        root = Path(self._tmp.name)
        self.folder = root / "Documents"
        self.folder.mkdir()
        (self.folder / "lease.txt").write_text(
            "The lease says pets are allowed with a $200 deposit. No smoking inside.")
        (self.folder / "todo.txt").write_text("Buy milk. Call mom at noon.")
        self.mem = MemoryStore(root / "m.db", embedder=FakeEmbedder())
        self.kb = KnowledgeBase([self.folder], self.mem, embedder=FakeEmbedder(), chunk_size=200)

    def tearDown(self):
        self._tmp.cleanup()

    def test_index_and_count(self):
        self.assertEqual(self.kb.index_files(), 2)
        self.assertEqual(self.kb.count(), 2)

    def test_semantic_query(self):
        self.kb.index_files()
        results = self.kb.query("are pets allowed", top_k=2)
        self.assertTrue(results)
        # Best match is the lease chunk.
        self.assertIn("pets", results[0][0].lower())
        self.assertIn("lease", results[0][1].lower())

    def test_keyword_fallback(self):
        kb = KnowledgeBase([self.folder], MemoryStore(Path(self._tmp.name) / "plain.db"))
        kb.index_files()
        results = kb.query("pets", top_k=2)
        self.assertTrue(any("pets" in r[0].lower() for r in results))

    def test_query_empty(self):
        self.assertEqual(self.kb.query("   "), [])

    def test_reindex_skips_unchanged(self):
        self.assertEqual(self.kb.index_files(), 2)
        self.assertEqual(self.kb.index_files(), 0)  # nothing changed

    def test_reindex_changed_doc_no_orphan_embeddings(self):
        self.kb.index_files()
        # Rewrite the lease file with different content -> reindex replaces chunks.
        (self.folder / "lease.txt").write_text("Completely new content about wifi routers.")
        self.kb.index_files()
        # Every stored chunk embedding must still point at a live chunk.
        embedding_refs = [int(r) for r, _v in self.mem.all_chunk_embeddings()]
        live_chunks = self.mem.get_chunks(embedding_refs)
        self.assertEqual(len(embedding_refs), len(live_chunks))

    def test_skip_hidden_dirs(self):
        hidden = self.folder / ".git"
        hidden.mkdir()
        (hidden / "secret.txt").write_text("should not be indexed")
        self.kb.index_files()
        docs = self.kb.memory.search_chunks("secret")
        self.assertEqual(docs, [])


if __name__ == "__main__":
    unittest.main()
