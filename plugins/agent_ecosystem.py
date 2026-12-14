"""Jarvis commands for the unified vendored agent ecosystem."""
from __future__ import annotations

import re

PLUGIN_NAME = "agent_ecosystem"
PERMISSIONS = ["files"]
TRIGGERS = [
    "agent ecosystem status",
    "ecosystem status",
    "search agent skills",
    "search agency agents",
    "find an agency agent",
    "reef status",
    "codebase memory status",
    "orca status",
    "openmontage status",
]


def _format_status(report: dict) -> str:
    parts = []
    for name, item in report.get("projects", {}).items():
        state = "present" if item.get("present") else "missing"
        parts.append(f"{name}: {state} ({item.get('license', 'unknown')})")
    extras = [
        f"skill files indexed: {report.get('skill_files', 0)}",
        f"codebase-memory-mcp executable: {'yes' if report.get('codebase_memory_command') else 'no'}",
        f"Node: {'yes' if report.get('node') else 'no'}",
        f"FFmpeg: {'yes' if report.get('ffmpeg') else 'no'}",
        "No cloud or paid API was configured by this bridge.",
    ]
    return "Agent ecosystem: " + "; ".join(parts + extras)


def handle(text: str, context: dict) -> dict:
    from core import agent_ecosystem

    lower = text.strip().lower()
    if "status" in lower:
        return {"success": True, "message": _format_status(agent_ecosystem.status())}

    match = re.search(
        r"(?:search|find)\s+(?:the\s+)?(?:agent\s+skills?|agency\s+agents?)\s+(?:for\s+)?(.+)$",
        text.strip(),
        re.IGNORECASE,
    )
    if not match:
        match = re.search(r"search\s+openmontage\s+skills?\s+(?:for\s+)?(.+)$", text.strip(), re.IGNORECASE)
    if match:
        query = match.group(1).strip()
        results = agent_ecosystem.search(query)
        if not results:
            return {"success": True, "message": f"No vendored agent skill matched '{query}'."}
        lines = [f"{r['repo']}/{r['name']}: {r['snippet']} ({r['path']})" for r in results]
        return {"success": True, "message": f"Agent-skill matches for '{query}': " + " | ".join(lines)}

    return {
        "success": True,
        "message": "Say 'agent ecosystem status' or 'search agent skills for <topic>'.",
    }
