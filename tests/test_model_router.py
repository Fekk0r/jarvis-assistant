"""Tests for the model router (per-role model + options resolution)."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from core import model_router  # noqa: E402


class TestModelRouter(unittest.TestCase):
    def test_defaults_resolve(self):
        # Every role resolves to a non-empty string even if config has defaults.
        for role in ("chat", "intent", "code", "embed", "vision"):
            self.assertTrue(model_router.model_for(role))

    def test_options_for_intent_is_deterministic(self):
        opts = model_router.options_for("intent")
        self.assertEqual(opts.get("temperature"), 0.0)

    def test_options_for_chat_has_context(self):
        opts = model_router.options_for("chat")
        self.assertIn("num_ctx", opts)
        self.assertGreater(opts["num_ctx"], 0)

    def test_model_for_falls_back_to_ollama_model(self):
        fallback = model_router.model_for("nonexistent_role")
        self.assertEqual(fallback, model_router.model_for("chat") or fallback)

    def test_base_url_no_trailing_slash(self):
        self.assertFalse(model_router.base_url().endswith("/"))

    def test_keep_alive_nonempty(self):
        self.assertTrue(model_router.keep_alive())


if __name__ == "__main__":
    unittest.main()
