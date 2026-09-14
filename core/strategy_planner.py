"""Local strategy and planning store for the agent project layer.

It replaces paid planning SaaS with a small, human-readable JSON document.
No network, cloud account, or external API is involved.
"""
from __future__ import annotations

import copy
import json
import os
import tempfile
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

_DEFAULT = {
    "project": "Jarvis Assistant",
    "use_cases": ["Windows personal assistant", "local self-evolving agent"],
    "personas": ["owner/operator", "autonomous local agent"],
    "success_metrics": ["works offline", "no paid API dependency", "auditable changes"],
    "constraints": ["Windows-first", "20 GB RAM / 6 GB VRAM", "no paid APIs"],
}
_SECTIONS = tuple(k for k in _DEFAULT if k != "project")


class StrategyStore:
    """Atomic JSON-backed strategy, persona, metrics and constraints store."""

    def __init__(self, path: str | Path):
        self.path = Path(path)
        self._lock = threading.RLock()

    def _read(self) -> dict[str, Any]:
        if not self.path.exists():
            return {**copy.deepcopy(_DEFAULT), "updated_at": None}
        try:
            value = json.loads(self.path.read_text(encoding="utf-8"))
            return value if isinstance(value, dict) else {**copy.deepcopy(_DEFAULT)}
        except (OSError, ValueError):
            return {**copy.deepcopy(_DEFAULT), "updated_at": None}

    def snapshot(self) -> dict[str, Any]:
        with self._lock:
            value = self._read()
            for key in _SECTIONS:
                if not isinstance(value.get(key), list):
                    value[key] = []
            return copy.deepcopy(value)

    def save(self, value: dict[str, Any]) -> dict[str, Any]:
        if not isinstance(value, dict):
            raise TypeError("strategy must be a mapping")
        normalized = copy.deepcopy(value)
        normalized.setdefault("project", _DEFAULT["project"])
        for key in _SECTIONS:
            items = normalized.get(key, [])
            if not isinstance(items, list):
                raise ValueError(f"strategy section '{key}' must be a list")
            normalized[key] = list(dict.fromkeys(str(item).strip() for item in items if str(item).strip()))
        normalized["updated_at"] = datetime.now(timezone.utc).isoformat()
        with self._lock:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            fd, name = tempfile.mkstemp(prefix="strategy-", suffix=".json", dir=self.path.parent)
            try:
                with os.fdopen(fd, "w", encoding="utf-8") as handle:
                    json.dump(normalized, handle, indent=2, ensure_ascii=False)
                    handle.write("\n")
                Path(name).replace(self.path)
            finally:
                if os.path.exists(name):
                    os.unlink(name)
        return copy.deepcopy(normalized)

    def add(self, section: str, value: str) -> dict[str, Any]:
        if section not in _SECTIONS:
            raise ValueError(f"unknown strategy section: {section}")
        snapshot = self.snapshot()
        snapshot.setdefault(section, []).append(str(value).strip())
        return self.save(snapshot)

    def render(self) -> str:
        value = self.snapshot()
        lines = [f"# {value.get('project', _DEFAULT['project'])}", ""]
        labels = {
            "use_cases": "Use cases",
            "personas": "Users and personas",
            "success_metrics": "Success metrics",
            "constraints": "Constraints",
        }
        for key in _SECTIONS:
            lines.append(f"## {labels[key]}")
            lines.extend(f"- {item}" for item in value.get(key, []))
            lines.append("")
        return "\n".join(lines).rstrip()


def default_store(data_dir: str | Path, filename: str = "agent_strategy.json") -> StrategyStore:
    return StrategyStore(Path(data_dir) / filename)
