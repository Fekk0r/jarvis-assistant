"""Jarvis bridge for local OpenSpace skill discovery and health checks."""
from __future__ import annotations

import re

PERMISSIONS = ["files"]
PLUGIN_NAME = "openspace"
TRIGGERS = [
    "openspace status",
    "openspace health",
    "openspace skills",
    "search openspace skills",
    "find openspace skill",
]


def _format_doctor(report: dict) -> str:
    runtime = "ready" if report.get("full_runtime_ready") else "not ready"
    missing = report.get("missing_dependencies") or []
    missing_text = ", ".join(missing) if missing else "none"
    return (
        f"OpenSpace is vendored at {report.get('path')}. "
        f"Local skill search: {report.get('local_search_ready')}. "
        f"Full MCP runtime: {runtime}. Python {report.get('python')} "
        f"(requires 3.12+); missing optional packages: {missing_text}. "
        "Cloud mode: off."
    )


def handle(text: str, context: dict) -> dict:
    from core import openspace_gateway

    lower = text.strip().lower()
    if "status" in lower or "health" in lower:
        return {"success": True, "message": _format_doctor(openspace_gateway.doctor())}

    match = re.search(
        r"(?:search|find)\s+(?:the\s+)?openspace\s+skills?\s+(?:for\s+)?(.+)$",
        text.strip(),
        re.IGNORECASE,
    )
    if not match:
        match = re.search(r"openspace\s+skills?\s+(.+)$", text.strip(), re.IGNORECASE)
    if match:
        query = match.group(1).strip()
        results = openspace_gateway.search(query)
        if not results:
            return {"success": True, "message": f"No local OpenSpace skill matched '{query}'."}
        lines = [
            f"{row['name']}: {row.get('description') or 'no description'} ({row['path']})"
            for row in results
        ]
        return {"success": True, "message": f"OpenSpace skill matches for '{query}': " + " | ".join(lines)}

    return {
        "success": True,
        "message": "Say 'openspace status' or 'search openspace skills for <topic>'.",
    }
