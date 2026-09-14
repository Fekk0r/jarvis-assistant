"""Local DAG workflow runner for agent orchestration.

It executes only handlers supplied by Jarvis; it does not spawn shells or
contact providers. Retries and dependencies are explicit and auditable.
"""
from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Any, Callable

from core.logging_utils import add_log


@dataclass
class WorkflowStep:
    name: str
    handler: Callable[[dict[str, Any]], Any]
    depends_on: list[str] = field(default_factory=list)
    retries: int = 0


class WorkflowEngine:
    def run(self, steps: list[WorkflowStep], context: dict[str, Any] | None = None) -> dict[str, Any]:
        ctx = dict(context or {})
        by_name = {step.name: step for step in steps}
        if len(by_name) != len(steps):
            raise ValueError("workflow step names must be unique")
        unknown = {dep for step in steps for dep in step.depends_on if dep not in by_name}
        if unknown:
            raise ValueError(f"unknown workflow dependency: {sorted(unknown)}")
        pending = {step.name: set(step.depends_on) for step in steps}
        results: dict[str, Any] = {}
        order: list[str] = []
        while pending:
            ready = sorted(name for name, deps in pending.items() if not deps)
            if not ready:
                raise ValueError("workflow dependency cycle")
            for name in ready:
                step = by_name[name]
                started = time.monotonic()
                last_error = None
                for attempt in range(step.retries + 1):
                    try:
                        payload = dict(ctx)
                        payload["results"] = dict(results)
                        results[name] = step.handler(payload)
                        last_error = None
                        break
                    except Exception as exc:  # handlers are isolated per step
                        last_error = exc
                        add_log("workflow", f"{name} attempt {attempt + 1} failed: {exc}")
                if last_error is not None:
                    return {"success": False, "failed_step": name, "error": str(last_error), "results": results, "order": order}
                order.append(name)
                add_log("workflow", f"completed {name} in {(time.monotonic() - started) * 1000:.1f}ms")
                pending.pop(name)
            for deps in pending.values():
                deps.difference_update(ready)
        return {"success": True, "results": results, "order": order}
