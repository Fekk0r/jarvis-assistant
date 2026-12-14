"""Unified, local-first catalog for the newly vendored agent systems.

This bridge makes Reef, Agency Agents, Codebase Memory MCP, Orca, and
OpenMontage useful together without starting a remote service, downloading
binaries, or requiring a paid API. It searches their pinned Markdown skills
and reports which optional runtimes are available. External MCP servers are
never launched implicitly.
"""
from __future__ import annotations

import os
import re
import shutil
import sys
from pathlib import Path
from typing import Any

from core.vendor import VENDOR_DIR

REPOSITORIES: dict[str, dict[str, Any]] = {
    "reef": {
        "path": VENDOR_DIR / "reef",
        "source": "https://github.com/diepzee/reef",
        "commit": "4cba8867e406fd8352c8783a5505e8d1a422b656",
        "license": "AGPL-3.0-or-later",
        "role": "shared Markdown memory over MCP",
        "mode": "optional remote MCP; credentials/invitation required",
    },
    "agency-agents": {
        "path": VENDOR_DIR / "agency-agents",
        "source": "https://github.com/msitarzewski/agency-agents",
        "commit": "ad9264e309bd5e5422c04784372d7841b1e5d604",
        "license": "MIT",
        "role": "specialist agent-persona library",
        "mode": "local Markdown reference",
    },
    "codebase-memory-mcp": {
        "path": VENDOR_DIR / "codebase-memory-mcp",
        "source": "https://github.com/DeusData/codebase-memory-mcp",
        "commit": "339b3f4097aa6ede22fc382ab7fd320d93c498b8",
        "license": "MIT",
        "role": "local code knowledge-graph MCP",
        "mode": "optional local stdio binary",
    },
    "orca": {
        "path": VENDOR_DIR / "orca",
        "source": "https://github.com/stablyai/orca",
        "commit": "c6a72169843ececf3a21da370ac50c5c5a4e6462",
        "license": "MIT",
        "role": "parallel coding-agent ADE/worktree orchestrator",
        "mode": "desktop reference; not embedded into Jarvis",
    },
    "openmontage": {
        "path": VENDOR_DIR / "OpenMontage",
        "source": "https://github.com/calesthio/OpenMontage",
        "commit": "08e2151fa02de28a5d6a312b3d575692bf147ad7",
        "license": "AGPL-3.0-or-later",
        "role": "agentic local-first video-production pipelines",
        "mode": "local tools/skills reference; paid providers remain optional",
    },
}


def _skill_roots() -> list[tuple[str, Path]]:
    roots = [
        ("agency-agents", REPOSITORIES["agency-agents"]["path"]),
        ("openmontage", REPOSITORIES["openmontage"]["path"] / ".agents" / "skills"),
        ("openmontage", REPOSITORIES["openmontage"]["path"] / "skills"),
        ("orca", REPOSITORIES["orca"]["path"] / "skills"),
        ("orca", REPOSITORIES["orca"]["path"] / "skill-guides"),
        ("reef", REPOSITORIES["reef"]["path"] / "skills"),
    ]
    return [(repo, root) for repo, root in roots if root.is_dir()]


def _iter_markdown(root: Path):
    try:
        candidates = root.rglob("*.md")
    except OSError:
        return
    for path in candidates:
        try:
            if path.is_file() and path.stat().st_size <= 256 * 1024:
                yield path.resolve()
        except OSError:
            continue


def _snippet(text: str, terms: list[str]) -> str:
    compact = " ".join(text.split())
    lower = compact.lower()
    positions = [lower.find(term) for term in terms if lower.find(term) >= 0]
    start = max(0, min(positions) - 100) if positions else 0
    return compact[start : start + 360]


def search(query: str, limit: int = 10) -> list[dict[str, Any]]:
    """Search the vendored agent/persona/production skills by keyword."""
    terms = [term.lower() for term in re.findall(r"[\w-]+", str(query or "")) if len(term) > 1]
    if not terms:
        return []
    rows: list[dict[str, Any]] = []
    seen: set[str] = set()
    for repo, root in _skill_roots():
        for path in _iter_markdown(root):
            key = os.path.normcase(str(path))
            if key in seen:
                continue
            seen.add(key)
            try:
                text = path.read_text(encoding="utf-8")
            except (OSError, UnicodeError):
                continue
            lower = text.lower()
            score = sum(lower.count(term) for term in terms)
            stem = path.stem.lower().replace("_", "-")
            score += sum(3 for term in terms if term in stem)
            if score <= 0:
                continue
            rows.append({
                "repo": repo,
                "name": path.stem,
                "path": str(path),
                "score": score,
                "snippet": _snippet(text, terms),
            })
    rows.sort(key=lambda row: (-int(row["score"]), row["repo"], row["name"].lower()))
    return rows[: max(1, min(int(limit), 25))]


def status() -> dict[str, Any]:
    """Return a non-invasive status report for every cloned project."""
    projects: dict[str, dict[str, Any]] = {}
    for name, spec in REPOSITORIES.items():
        path = Path(spec["path"])
        projects[name] = {
            "present": path.is_dir(),
            "license_present": (path / "LICENSE").is_file(),
            "path": str(path),
            "commit": spec["commit"],
            "license": spec["license"],
            "role": spec["role"],
            "mode": spec["mode"],
        }
    return {
        "projects": projects,
        "all_present": all(row["present"] for row in projects.values()),
        "skill_files": sum(1 for _, root in _skill_roots() for _ in _iter_markdown(root)),
        "python": ".".join(map(str, sys.version_info[:3])),
        "node": shutil.which("node") or "",
        "ffmpeg": shutil.which("ffmpeg") or "",
        "codebase_memory_command": shutil.which("codebase-memory-mcp") or "",
        "cloud_and_paid_apis": "not configured by this bridge",
    }


def mcp_targets() -> dict[str, dict[str, Any]]:
    """Return explicit MCP targets, without connecting to any of them."""
    return {
        "reef": {
            "transport": "streamable-http",
            "url": "https://reefwith.me/mcp",
            "requires_auth": True,
            "local_clone": str(REPOSITORIES["reef"]["path"]),
        },
        "codebase-memory-mcp": {
            "transport": "stdio",
            "command": shutil.which("codebase-memory-mcp") or "codebase-memory-mcp",
            "requires_auth": False,
            "local_clone": str(REPOSITORIES["codebase-memory-mcp"]["path"]),
        },
    }
