"""
Structured multi-task plan produced by comprehension.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, List, Optional


@dataclass
class PlannedTask:
    id: str
    segment_text: str
    intent: str
    tool: str
    arguments: dict[str, Any]
    role: str = "role_automation"
    depends_on: List[str] = field(default_factory=list)
    confidence: float = 1.0


@dataclass
class TaskGraph:
    tasks: List[PlannedTask]
    raw_text: str
    clarifications: List[str] = field(default_factory=list)
    planner: str = "rules"  # rules | llm

    @property
    def is_empty(self) -> bool:
        return not self.tasks

    @property
    def min_confidence(self) -> float:
        if not self.tasks:
            return 0.0
        return min(t.confidence for t in self.tasks)

    def execution_waves(self) -> List[List[PlannedTask]]:
        """Topological waves: tasks with satisfied deps run together."""
        if not self.tasks:
            return []
        done: set[str] = set()
        remaining = {t.id: t for t in self.tasks}
        waves: List[List[PlannedTask]] = []
        while remaining:
            wave = [
                t
                for t in remaining.values()
                if all(dep in done for dep in t.depends_on)
            ]
            if not wave:
                # cycle or bad deps — run everything left in one wave
                waves.append(list(remaining.values()))
                break
            waves.append(wave)
            for t in wave:
                done.add(t.id)
                del remaining[t.id]
        return waves


@dataclass
class TaskRunResult:
    task_id: str
    tool: str
    ok: bool
    detail: str = ""
    error: str = ""
    raw_json: str = ""
