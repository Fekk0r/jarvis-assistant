"""The ten-layer, free/local Jarvis agent architecture shown in AGENT_STACK.md."""
from __future__ import annotations

LAYERS = (
    (1, "strategy_planning", "core/strategy_planner.py", "use cases, personas, metrics, constraints"),
    (2, "agent_design", "core/agent_design.py", "roles, task decomposition, workflows, actions"),
    (3, "model_layer", "core/model_router.py + core/model_policy.py + Ollama", "local model selection, prompts, bounded options, guarded outputs"),
    (4, "memory_knowledge", "core/memory.py + core/tencent_memory.py + core/local_vectors.py + core/openwolf_gateway.py", "SQLite memory, layered recall, local vectors, RAG, project-memory reference"),
    (5, "tools_integrations", "plugins/ + core/plugin_loader.py", "local tools, plugins, MCP bridges, connectors"),
    (6, "orchestration_logic", "core/workflow_engine.py + core/automation.py", "DAG workflows, scheduling, multi-step execution"),
    (7, "guardrails_safety", "core/guardrails.py + core/skill_manager.py", "local-only policy, AST scan, rollback, secret scrubbing"),
    (8, "observability_debugging", "core/logging_utils.py + core/observability.py", "audit logs, structured events, traces, counters"),
    (9, "deployment_infra", "install.bat + scripts/ + core/diagnostics.py", "Windows startup, local health, no hosted deployment"),
    (10, "monitor_improve", "core/feedback_loop.py + core/evolution.py", "outcomes, suggestions, self-evolution through gates"),
)

FORBIDDEN_BY_DEFAULT = ("paid APIs", "hosted vector databases", "cloud telemetry", "automatic remote MCP login")


def describe() -> dict:
    return {"layers": [{"number": n, "name": name, "implementation": impl, "scope": scope} for n, name, impl, scope in LAYERS], "forbidden_by_default": list(FORBIDDEN_BY_DEFAULT)}
