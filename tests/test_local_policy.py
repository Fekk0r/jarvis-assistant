import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from core.model_policy import is_local_endpoint, safe_options, select, validate_endpoint  # noqa: E402
from core.runtime_health import format_report, snapshot  # noqa: E402


class TestLocalPolicy(unittest.TestCase):
    def test_local_model_selection(self):
        selected = select("chat", "llama3.2")
        self.assertEqual(selected["endpoint"], "http://localhost:11434")
        self.assertTrue(is_local_endpoint(selected["endpoint"]))

    def test_remote_model_is_rejected(self):
        with self.assertRaises(ValueError):
            select("chat", "llama", "https://api.example.test")

    def test_paid_name_is_rejected(self):
        with self.assertRaises(ValueError):
            select("chat", "openai-gpt")

    def test_options_are_bounded(self):
        options = safe_options({"num_ctx": 999999, "temperature": "bad", "top_p": 0.8})
        self.assertEqual(options["num_ctx"], 32768)
        self.assertEqual(options["top_p"], 0.8)
        self.assertNotIn("temperature", options)

    def test_runtime_health_is_local_and_side_effects_are_scoped(self):
        with tempfile.TemporaryDirectory() as directory:
            checks = snapshot(Path(directory))
            self.assertTrue(checks["data_dir_writable"])
            self.assertTrue(checks["ollama_is_local"])
            self.assertIn("Jarvis", format_report(checks))


if __name__ == "__main__":
    unittest.main()
