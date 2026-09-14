"""Safe bridge to the vendored Cytostack OpenWolf project.

OpenWolf is kept as a local Node.js reference/runtime for portable project
memory and context governance. Jarvis only reports/searches its documentation
by default; it never runs npm/pnpm, starts a daemon, installs hooks, or makes
network calls automatically.
"""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from core.vendor import VENDOR_DIR

OPENWOLF_DIR = VENDOR_DIR / "openwolf"
OPENWOLF_COMMIT = "06ed8813efb27ced3523467ef594d64c9caf45a8"


def status() -> dict[str, Any]:
    package = {}
    package_path = OPENWOLF_DIR / "package.json"
    try:
        package = json.loads(package_path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        pass
    return {
        "present": OPENWOLF_DIR.is_dir(),
        "version": package.get("version", ""),
        "license": package.get("license", "AGPL-3.0-only"),
        "commit": OPENWOLF_COMMIT,
        "node_requirement": package.get("engines", {}).get("node", ">=20"),
        "mode": "local reference; runtime is opt-in",
        "network_by_default": False,
        "paid_api_configured": False,
        "path": str(OPENWOLF_DIR),
    }


def _markdown_files():
    for root in (OPENWOLF_DIR / "docs", OPENWOLF_DIR / "src" / "templates", OPENWOLF_DIR):
        if not root.is_dir():
            continue
        try:
            for path in root.rglob("*.md"):
                if path.is_file() and path.stat().st_size <= 256 * 1024:
                    yield path
        except OSError:
            continue


def search(query: str, limit: int = 10) -> list[dict[str, Any]]:
    terms = [term.lower() for term in re.findall(r"[\w-]+", str(query or "")) if len(term) > 1]
    if not terms:
        return []
    rows = []
    seen = set()
    for path in _markdown_files():
        if path in seen:
            continue
        seen.add(path)
        try:
            text = path.read_text(encoding="utf-8")
        except (OSError, UnicodeError):
            continue
        lower = text.lower()
        score = sum(lower.count(term) for term in terms)
        if score <= 0:
            continue
        compact = " ".join(text.split())
        positions = [lower.find(term) for term in terms if lower.find(term) >= 0]
        start = max(0, min(positions) - 100) if positions else 0
        rows.append({
            "name": path.stem,
            "path": str(path),
            "score": score,
            "snippet": compact[start:start + 360],
        })
    rows.sort(key=lambda row: (-row["score"], row["name"].lower()))
    return rows[:max(1, min(int(limit), 25))]
