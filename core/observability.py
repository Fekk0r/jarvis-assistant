"""Local observability: structured events, counters, traces and metrics.

Data stays in a rotating JSONL file and memory; no LangSmith, Datadog,
Sentry, Grafana, or other hosted telemetry is used.
"""
from __future__ import annotations

import json
import threading
import time
from collections import Counter
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


class LocalObservability:
    def __init__(self, path: str | Path | None = None, max_events: int = 1000):
        self.path = Path(path) if path else None
        self.max_events = max_events
        self.events: list[dict[str, Any]] = []
        self.counters: Counter[str] = Counter()
        self._lock = threading.RLock()

    def record(self, name: str, status: str = "ok", duration_ms: float | None = None, **fields: Any) -> dict[str, Any]:
        event = {"timestamp": datetime.now(timezone.utc).isoformat(), "name": name, "status": status}
        if duration_ms is not None:
            event["duration_ms"] = round(float(duration_ms), 3)
        event.update(fields)
        with self._lock:
            self.events.append(event)
            self.events = self.events[-self.max_events:]
            self.counters[f"{name}.{status}"] += 1
            if self.path:
                self.path.parent.mkdir(parents=True, exist_ok=True)
                with self.path.open("a", encoding="utf-8") as handle:
                    handle.write(json.dumps(event, ensure_ascii=False) + "\n")
        return event

    @contextmanager
    def trace(self, name: str, **fields: Any):
        started = time.monotonic()
        try:
            yield
        except Exception as exc:
            self.record(name, "error", (time.monotonic() - started) * 1000, error=str(exc), **fields)
            raise
        else:
            self.record(name, "ok", (time.monotonic() - started) * 1000, **fields)

    def summary(self) -> dict[str, Any]:
        with self._lock:
            return {"counters": dict(self.counters), "events": len(self.events)}
