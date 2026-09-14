"""Dependency-free agent design primitives: roles, tasks and workflows."""
from __future__ import annotations

import json
import tempfile
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Callable


@dataclass
class AgentRole:
    name: str
    mission: str
    capabilities: list[str] = field(default_factory=list)
    constraints: list[str] = field(default_factory=list)


@dataclass
class TaskNode:
    name: str
    description: str
    depends_on: list[str] = field(default_factory=list)


@dataclass
class WorkflowSpec:
    name: str
    tasks: list[TaskNode] = field(default_factory=list)

    def validate(self) -> None:
        names = [task.name for task in self.tasks]
        if len(names) != len(set(names)):
            raise ValueError("workflow task names must be unique")
        known = set(names)
        for task in self.tasks:
            unknown = set(task.depends_on) - known
            if unknown:
                raise ValueError(f"unknown task dependency: {sorted(unknown)}")
        self.topological_order()

    def topological_order(self) -> list[str]:
        remaining = {task.name: set(task.depends_on) for task in self.tasks}
        order: list[str] = []
        while remaining:
            ready = sorted(name for name, deps in remaining.items() if not deps)
            if not ready:
                raise ValueError("workflow contains a dependency cycle")
            order.extend(ready)
            for name in ready:
                remaining.pop(name)
            for deps in remaining.values():
                deps.difference_update(ready)
        return order


class AgentDesignRegistry:
    """Local JSON registry for reusable roles and workflow definitions."""

    def __init__(self, path: str | Path):
        self.path = Path(path)
        self.roles: dict[str, AgentRole] = {}
        self.workflows: dict[str, WorkflowSpec] = {}

    def add_role(self, role: AgentRole) -> None:
        if not role.name.strip() or not role.mission.strip():
            raise ValueError("role name and mission are required")
        self.roles[role.name] = role

    def add_workflow(self, workflow: WorkflowSpec) -> None:
        workflow.validate()
        self.workflows[workflow.name] = workflow

    def save(self) -> None:
        payload = {
            "roles": [asdict(role) for role in self.roles.values()],
            "workflows": [asdict(workflow) for workflow in self.workflows.values()],
        }
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile("w", encoding="utf-8", dir=self.path.parent, delete=False) as handle:
            json.dump(payload, handle, indent=2, ensure_ascii=False)
            handle.write("\n")
            temp = Path(handle.name)
        temp.replace(self.path)

    def load(self) -> None:
        if not self.path.exists():
            return
        payload = json.loads(self.path.read_text(encoding="utf-8"))
        self.roles = {
            item["name"]: AgentRole(**item)
            for item in payload.get("roles", [])
        }
        self.workflows = {}
        for item in payload.get("workflows", []):
            workflow = WorkflowSpec(
                name=item["name"],
                tasks=[TaskNode(**task) for task in item.get("tasks", [])],
            )
            workflow.validate()
            self.workflows[workflow.name] = workflow

    def export(self) -> dict[str, Any]:
        return {
            "roles": [asdict(role) for role in self.roles.values()],
            "workflows": [asdict(workflow) for workflow in self.workflows.values()],
        }
