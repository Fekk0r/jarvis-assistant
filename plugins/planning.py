"""Local strategy/planning commands; replaces paid planning SaaS."""
from __future__ import annotations

import re

import config
from core.strategy_planner import default_store

PLUGIN_NAME = "planning"
PERMISSIONS = ["files"]
TRIGGERS = ["project strategy", "agent strategy", "agent plan"]


def handle(text: str, context: dict) -> dict:
    store = default_store(config.DATA_DIR, getattr(config, "AGENT_STRATEGY_FILE", "agent_strategy.json"))
    lower = text.lower().strip()
    if "show" in lower or lower in {"project strategy", "agent strategy", "agent plan"}:
        return {"success": True, "message": store.render()}
    match = re.search(r"(?:add|set)\s+(use case|persona|success metric|constraint)\s*[:=]?\s*(.+)$", text, re.I)
    if match:
        section = {"use case": "use_cases", "persona": "personas", "success metric": "success_metrics", "constraint": "constraints"}[match.group(1).lower()]
        store.add(section, match.group(2).strip())
        return {"success": True, "message": f"Added {match.group(1)} to the local strategy."}
    return {"success": True, "message": "Say 'show project strategy' or 'add constraint: no paid APIs'."}
