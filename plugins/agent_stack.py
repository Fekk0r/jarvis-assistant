"""Expose the free/local ten-layer architecture to Jarvis."""
from __future__ import annotations

from core.agent_stack import describe

PLUGIN_NAME = "agent_stack"
PERMISSIONS = []
TRIGGERS = ["agent architecture", "agent stack", "show agent layers", "free local architecture"]


def handle(text: str, context: dict) -> dict:
    info = describe()
    lines = [f"{row['number']}. {row['name']}: {row['scope']} [{row['implementation']}]" for row in info["layers"]]
    return {"success": True, "message": "Free/local Jarvis architecture: " + " | ".join(lines) + ". Never enabled: " + ", ".join(info["forbidden_by_default"])}
