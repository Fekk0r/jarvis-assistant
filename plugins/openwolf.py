"""Expose safe OpenWolf status and documentation search to Jarvis."""
from __future__ import annotations

from core import openwolf_gateway

PLUGIN_NAME = "openwolf"
PERMISSIONS = []
TRIGGERS = ["openwolf status", "search openwolf docs", "openwolf documentation"]


def handle(text: str, context: dict) -> dict:
    lower = text.lower()
    if "status" in lower:
        info = openwolf_gateway.status()
        message = (
            f"OpenWolf {info['version'] or 'source'} is "
            f"{'available' if info['present'] else 'not present'}; "
            f"license {info['license']}; local reference mode; "
            "no daemon, package install, or network call was started."
        )
        return {"success": True, "message": message}
    query = lower.split("search openwolf docs", 1)[-1].strip() or "memory hooks"
    rows = openwolf_gateway.search(query)
    if not rows:
        return {"success": True, "message": "No matching OpenWolf documentation found."}
    message = " | ".join(f"{row['name']}: {row['snippet']}" for row in rows[:5])
    return {"success": True, "message": message}
