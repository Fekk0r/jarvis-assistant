"""Small, dependency-light bridge to the vendored OpenSpace skill layer.

OpenSpace is a full optional runtime (Python 3.12+, MCP, LLM and GUI
backends). Jarvis should still work when those optional dependencies are not
installed, so the hot path deliberately uses only the standard library:
local SKILL.md discovery/search and a non-invasive health report.

The complete upstream source is retained in ``vendor/OpenSpace``. This module
does not enable OpenSpace cloud mode, upload data, or execute a skill merely
because it was discovered. A future MCP process can be enabled explicitly on
Windows after its dependencies are installed.
"""
from __future__ import annotations

import importlib.util
import os
import re
import sys
from pathlib import Path
from typing import Any

import config
from core.vendor import VENDOR_DIR, ensure_openspace

OPENSPACE_DIR = VENDOR_DIR / "OpenSpace"
OPENSPACE_PACKAGE = OPENSPACE_DIR / "openspace"


def _configured_roots() -> list[Path]:
    roots: list[Path] = [OPENSPACE_PACKAGE / "skills"]
    # Keep project-local skills visible without requiring the full OpenSpace
    # installation. The environment variable is the upstream-compatible way
    # to add host-agent skill directories.
    roots.extend([
        Path(config.BASE_DIR) / ".openspace" / "skills",
        Path(config.BASE_DIR) / ".agents" / "skills",
    ])
    raw = os.environ.get("OPENSPACE_HOST_SKILL_DIRS", "")
    roots.extend(Path(item.strip()).expanduser() for item in raw.split(os.pathsep) if item.strip())
    unique: list[Path] = []
    seen: set[str] = set()
    for root in roots:
        try:
            resolved = root.resolve()
        except OSError:
            resolved = root.absolute()
        key = os.path.normcase(str(resolved))
        if key not in seen:
            seen.add(key)
            unique.append(resolved)
    return unique


def _skill_files() -> list[Path]:
    files: list[Path] = []
    seen: set[str] = set()
    for root in _configured_roots():
        if not root.is_dir():
            continue
        try:
            candidates = root.rglob("SKILL.md")
        except OSError:
            continue
        for path in candidates:
            try:
                if not path.is_file():
                    continue
                resolved = path.resolve()
            except OSError:
                continue
            key = os.path.normcase(str(resolved))
            if key not in seen:
                seen.add(key)
                files.append(resolved)
    return sorted(files, key=lambda item: str(item).lower())


def _frontmatter(text: str) -> dict[str, str]:
    """Parse the simple name/description frontmatter without PyYAML."""
    if not text.startswith("---"):
        return {}
    result: dict[str, str] = {}
    for line in text.splitlines()[1:]:
        if line.strip() == "---":
            break
        if ":" not in line or line[:1].isspace():
            continue
        key, value = line.split(":", 1)
        result[key.strip().lower()] = value.strip().strip("\"'")
    return result


def _skill_row(path: Path) -> dict[str, Any]:
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeError) as exc:
        return {"name": path.parent.name, "path": str(path), "error": str(exc)}
    meta = _frontmatter(text)
    return {
        "name": path.parent.name,
        "display_name": meta.get("name", path.parent.name),
        "description": meta.get("description", ""),
        "path": str(path),
        "source": "bundled" if OPENSPACE_PACKAGE in path.parents else "local",
    }


def search(query: str, limit: int = 5) -> list[dict[str, Any]]:
    """Search locally available OpenSpace-format skills using stdlib scoring."""
    terms = [term.lower() for term in re.findall(r"[\w-]+", str(query or "")) if len(term) > 1]
    if not terms:
        return []
    rows: list[dict[str, Any]] = []
    for path in _skill_files():
        try:
            text = path.read_text(encoding="utf-8")
        except (OSError, UnicodeError):
            continue
        lower = text.lower()
        score = sum(lower.count(term) for term in terms)
        name = path.parent.name.lower()
        score += sum(3 for term in terms if term in name)
        if score <= 0:
            continue
        row = _skill_row(path)
        row["score"] = score
        rows.append(row)
    rows.sort(key=lambda row: (-int(row.get("score", 0)), str(row.get("name", "")).lower()))
    return rows[: max(1, min(int(limit), 20))]


def doctor() -> dict[str, Any]:
    """Report whether the vendored source and optional runtime are usable."""
    ensure_openspace()
    required_modules = {
        "dotenv": "python-dotenv",
        "openai": "openai",
        "jsonschema": "jsonschema",
        "bashlex": "bashlex",
        "mcp": "mcp",
        "anthropic": "anthropic",
        "PIL": "pillow",
        "numpy": "numpy",
        "flask": "flask",
        "pyautogui": "pyautogui",
        "pydantic": "pydantic",
        "aiohttp": "aiohttp",
        "requests": "requests",
        "websockets": "websockets",
    }
    missing = [package for module, package in required_modules.items()
               if importlib.util.find_spec(module) is None]
    python_ok = sys.version_info >= (3, 12)
    source_ok = OPENSPACE_PACKAGE.is_dir() and (OPENSPACE_DIR / "LICENSE").is_file()
    package_ok = importlib.util.find_spec("openspace") is not None
    return {
        "source_ok": source_ok,
        "package_ok": package_ok,
        "python": ".".join(map(str, sys.version_info[:3])),
        "python_ok": python_ok,
        "missing_dependencies": missing,
        "local_skill_count": len(_skill_files()),
        "cloud_mode": "off",
        "local_search_ready": source_ok,
        "full_runtime_ready": bool(source_ok and package_ok and python_ok and not missing),
        "path": str(OPENSPACE_DIR),
    }


def mcp_command() -> list[str]:
    """Return the explicit local MCP command without starting it."""
    return [sys.executable, "-m", "openspace.entrypoints.mcp.server"]
