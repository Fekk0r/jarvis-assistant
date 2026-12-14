"""Tests for semantic (embedding) retrieval and the keyword fallback."""
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from core.embeddings import cosine_similarity  # noqa: E402
from core.memory import MemoryStore  # noqa: E402


class FakeEmbedder:
    """Deterministic 3-dim embedder for tests: dimension i is 1.0 when the
    text mentions topic i, so 'wifi' and 'password' cluster together."""
    TOPICS = [("wifi", "password"), ("mom", "birthday"), ("milan", "city")]

    def embed(self, text):
        t = text.lower()
        return [1.0 if any(w in t for w in words) else 0.0 for words in self.TOPICS]


class TestCosine(unittest.TestCase):
    def test_identical(self):
        self.assertAlmostEqual(cosine_similarity([1, 0, 0], [1, 0, 0]), 1.0)

    def test_orthogonal(self):
        self.assertAlmostEqual(cosine_similarity([1, 0], [0, 1]), 0.0)

    def test_empty_vectors(self):
        self.assertEqual(cosine_similarity([], []), 0.0)

    def test_none(self):
        self.assertEqual(cosine_similarity(None, [1, 0]), 0.0)


class TestSemanticSearch(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.mem = MemoryStore(Path(self._tmp.name) / "m.db", embedder=FakeEmbedder())
        self.mem.remember_fact("wifi password", "hunter2")
        self.mem.remember_fact("moms birthday", "jan 5")
        self.mem.log_episode("uploaded the stream VOD", category="stream")

    def tearDown(self):
        self._tmp.cleanup()

    def test_semantic_fact_ranking(self):
        results = self.mem.semantic_search("what is my wifi password", kind="fact", limit=3)
        self.assertTrue(results)
        self.assertEqual(results[0]["key"], "wifi password")

    def test_semantic_episodes(self):
        results = self.mem.semantic_search("the stream was uploaded", kind="episode", limit=3)
        self.assertTrue(results)
        self.assertIn("uploaded the stream VOD", results[0]["summary"])

    def test_fallback_to_keyword_without_embedder(self):
        plain = MemoryStore(Path(self._tmp.name) / "plain.db")  # no embedder
        plain.remember_fact("wifi password", "hunter2")
        results = plain.semantic_search("wifi", kind="fact")
        self.assertTrue(any(r["key"] == "wifi password" for r in results))


if __name__ == "__main__":
    unittest.main()
