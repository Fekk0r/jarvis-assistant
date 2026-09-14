"""Local monitor/improve feedback loop."""
from __future__ import annotations

import json
import threading
from collections import Counter
from pathlib import Path
from typing import Any


class FeedbackLoop:
    def __init__(self, path: str | Path):
        self.path = Path(path)
        self._lock = threading.RLock()
        self.records: list[dict[str, Any]] = []
        self._load()

    def _load(self):
        try:
            value = json.loads(self.path.read_text(encoding="utf-8")) if self.path.exists() else []
            self.records = value if isinstance(value, list) else []
        except (OSError, ValueError):
            self.records = []

    def record(self, task: str, outcome: str, category: str = "general", note: str = "") -> dict[str, Any]:
        row = {"task": str(task), "outcome": str(outcome), "category": str(category), "note": str(note)}
        with self._lock:
            self.records.append(row)
            self.path.parent.mkdir(parents=True, exist_ok=True)
            self.path.write_text(json.dumps(self.records[-500:], indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        return row

    def summary(self) -> dict[str, Any]:
        with self._lock:
            outcomes = Counter(row.get("outcome", "unknown") for row in self.records)
            categories = Counter(row.get("category", "general") for row in self.records)
            return {"total": len(self.records), "outcomes": dict(outcomes), "categories": dict(categories)}

    def suggestions(self, minimum_failures: int = 2) -> list[str]:
        with self._lock:
            failures = Counter(row.get("category", "general") for row in self.records if row.get("outcome") in {"failed", "error"})
        return [f"Review the {category} workflow: {count} failures recorded." for category, count in failures.items() if count >= minimum_failures]
