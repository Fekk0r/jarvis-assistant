"""Tests for core.tencent_memory -- the Python port of TencentDB Agent
Memory's L0 -> L1 -> L2 -> L3 layered memory + hybrid RRF recall."""
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from core.memory import MemoryStore  # noqa: E402
from core.tencent_memory import LayeredMemory, rrf_fuse  # noqa: E402


class FakeEmbedder:
    """Deterministic toy embedder: 1.0 on the dimension matching a token."""
    def embed(self, text):
        t = text.lower()
        return [1.0 if w in t else 0.0 for w in ("wifi", "coffee", "brescia", "music")]


class TestRrfFuse(unittest.TestCase):
    def test_basic_fusion(self):
        scores = rrf_fuse([{"a": 1, "b": 2}, {"b": 1, "c": 2}])
        self.assertAlmostEqual(scores["a"], 1.0 / 61)
        self.assertAlmostEqual(scores["b"], 1.0 / 62 + 1.0 / 61)
        self.assertAlmostEqual(scores["c"], 1.0 / 62)

    def test_empty(self):
        self.assertEqual(rrf_fuse([]), {})


class TestLayeredMemory(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.mem = MemoryStore(Path(self._tmp.name) / "m.db", embedder=FakeEmbedder())
        self.facts = ["user likes dark mode", "user likes coffee",
                      "wifi password is hunter2"]
        self.lm = LayeredMemory(self.mem, extractor=lambda text: self.facts)

    def tearDown(self):
        self._tmp.cleanup()

    def test_record_is_l0_episode(self):
        ep_id = self.lm.record("user", "hello jarvis")
        self.assertIsNotNone(ep_id)
        eps = self.mem.recent_episodes(category="conversation")
        self.assertTrue(any(e["summary"] == "hello jarvis" for e in eps))

    def test_extract_l1_stores_deduped_facts(self):
        self.lm.record("user", "a")
        self.lm.record("user", "b")
        fresh = self.lm.extract_l1(recent=10)
        self.assertEqual(len(fresh), 3)
        # Running again should dedup to nothing new.
        self.assertEqual(self.lm.extract_l1(recent=10), [])
        l1 = self.mem.list_facts(source="l1")
        self.assertEqual(len(l1), 3)

    def test_build_scenes_clusters_shared_tokens(self):
        self.lm.record("user", "x")
        self.lm.extract_l1(recent=10)
        scenes = self.lm.build_scenes()
        # "user likes dark mode" + "user likes coffee" share tokens -> scene.
        self.assertTrue(any("dark" in s or "coffee" in s or "user_likes" in s for s in scenes))
        stored = self.mem.list_scenes()
        self.assertGreaterEqual(len(stored), 1)

    def test_build_persona_from_scenes_and_facts(self):
        self.lm.record("user", "x")
        self.lm.extract_l1(recent=10)
        self.lm.build_scenes()
        markdown = self.lm.build_persona()
        self.assertIn("Recurring scenarios", markdown)
        self.assertIn("Known facts", markdown)
        self.assertEqual(self.mem.get_persona()["markdown"], markdown)

    def test_build_persona_empty_when_no_data(self):
        self.assertIsNone(self.lm.build_persona())

    def test_recall_hybrid_returns_facts(self):
        self.mem.remember_fact("wifi password is hunter2", "true", source="l1")
        recalled = self.lm.recall("what is the wifi password", limit=3)
        self.assertTrue(recalled)
        self.assertTrue(any("hunter2" in r["text"] for r in recalled))

    def test_recall_empty_query(self):
        self.assertEqual(self.lm.recall("   "), [])

    def test_compose_context_top_down(self):
        self.mem.remember_fact("wifi password is hunter2", "true", source="l1")
        self.lm.build_persona()
        ctx = self.lm.compose_context("wifi")
        self.assertIn("hunter2", ctx)

    def test_on_turn_records_and_resets_counter(self):
        lm = LayeredMemory(self.mem, extractor=lambda text: ["a likes b"])
        lm.on_turn("user", "one", l1_every_n=3)
        lm.on_turn("user", "two", l1_every_n=3)
        # Counter not hit yet -> no distillation.
        self.assertEqual(lm._l0_since_l1, 2)
        self.assertEqual(self.mem.list_facts(source="l1"), [])
        # Third turn triggers the background distill.
        lm.on_turn("user", "three", l1_every_n=3)
        self.assertEqual(lm._l0_since_l1, 0)
        # Background thread runs extract_l1 -> facts appear (poll briefly).
        for _ in range(50):
            if self.mem.list_facts(source="l1"):
                break
            import time
            time.sleep(0.02)
        self.assertTrue(self.mem.list_facts(source="l1"))


if __name__ == "__main__":
    unittest.main()
