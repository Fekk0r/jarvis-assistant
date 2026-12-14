import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from core.agent_design import AgentDesignRegistry, AgentRole, TaskNode, WorkflowSpec  # noqa: E402
from core.agent_stack import describe  # noqa: E402
from core.feedback_loop import FeedbackLoop  # noqa: E402
from core.guardrails import local_url, scrub_secrets, validate_input  # noqa: E402
from core.local_vectors import LocalVectorStore  # noqa: E402
from core.observability import LocalObservability  # noqa: E402
from core.strategy_planner import StrategyStore  # noqa: E402
from core.workflow_engine import WorkflowEngine, WorkflowStep  # noqa: E402


class TestAgentStack(unittest.TestCase):
    def test_ten_layers_and_paid_defaults_forbidden(self):
        info = describe()
        self.assertEqual(len(info["layers"]), 10)
        self.assertIn("paid APIs", info["forbidden_by_default"])

    def test_strategy_is_atomic_and_local(self):
        with tempfile.TemporaryDirectory() as directory:
            store = StrategyStore(Path(directory) / "strategy.json")
            store.add("constraints", "no paid APIs")
            self.assertIn("no paid APIs", store.render())

    def test_workflow_checks_cycles(self):
        workflow = WorkflowSpec("cycle", [TaskNode("a", "A", ["b"]), TaskNode("b", "B", ["a"])])
        with self.assertRaises(ValueError):
            workflow.validate()

    def test_design_registry_round_trip(self):
        with tempfile.TemporaryDirectory() as directory:
            registry = AgentDesignRegistry(Path(directory) / "design.json")
            registry.add_role(AgentRole("planner", "decompose local tasks"))
            registry.add_workflow(WorkflowSpec("demo", [TaskNode("one", "first"), TaskNode("two", "second", ["one"])]))
            registry.save()
            loaded = AgentDesignRegistry(Path(directory) / "design.json")
            loaded.load()
            self.assertEqual(loaded.workflows["demo"].topological_order(), ["one", "two"])

    def test_local_vectors(self):
        with tempfile.TemporaryDirectory() as directory:
            store = LocalVectorStore(Path(directory) / "vectors.db")
            store.upsert("a", "alpha", [1, 0])
            store.upsert("b", "beta", [0, 1])
            self.assertEqual(store.search([1, 0])[0]["id"], "a")

    def test_workflow_engine_and_observability(self):
        seen = []
        result = WorkflowEngine().run([
            WorkflowStep("one", lambda ctx: seen.append("one") or 1),
            WorkflowStep("two", lambda ctx: seen.append(ctx["results"]["one"]) or 2, ["one"]),
        ])
        self.assertTrue(result["success"])
        self.assertEqual(seen, ["one", 1])
        metrics = LocalObservability()
        with metrics.trace("test"):
            pass
        self.assertEqual(metrics.summary()["counters"]["test.ok"], 1)

    def test_guardrails_and_feedback(self):
        self.assertTrue(local_url("http://localhost:11434"))
        self.assertEqual(scrub_secrets("api_key=secret123"), "api_key=[REDACTED]")
        self.assertFalse(validate_input("").allowed)
        with tempfile.TemporaryDirectory() as directory:
            loop = FeedbackLoop(Path(directory) / "feedback.json")
            loop.record("x", "failed", "browser")
            loop.record("x", "failed", "browser")
            self.assertTrue(loop.suggestions())


if __name__ == "__main__":
    unittest.main()
