"""
Convert validated IntentPlan → TaskGraph (same executor as rule comprehension).
"""

from __future__ import annotations

import uuid
from typing import Optional

from app.agents.reasoning.comprehension import _collapse_redundant_safari_launch
from app.agents.reasoning.intent_schema import INTENT_TOOLS, TOOL_TO_INTENT, IntentPlan
from app.agents.reasoning.intent_slots import finalize_graph
from app.agents.reasoning.task_graph import PlannedTask, TaskGraph
from app.agents.reasoning.turn_context import TurnContext


def _new_id() -> str:
    return uuid.uuid4().hex[:8]


def intent_plan_to_graph(
    plan: IntentPlan,
    *,
    raw_text: str,
    context: Optional[TurnContext] = None,
) -> TaskGraph:
    clarifications = [plan.clarification] if plan.clarification else []
    tasks: list[PlannedTask] = []
    for item in plan.intents:
        if item.tool not in INTENT_TOOLS:
            continue
        args = {k: v for k, v in (item.slots or {}).items() if v is not None}
        if item.tool == "safari_search" and "read_results" not in args:
            args["read_results"] = True
        if item.tool == "calendar_list_events" and "range_hint" not in args:
            args["range_hint"] = "today"
        tasks.append(
            PlannedTask(
                id=_new_id(),
                segment_text=raw_text,
                intent=TOOL_TO_INTENT.get(item.tool, item.tool),
                tool=item.tool,
                arguments=args,
                confidence=float(item.confidence),
            )
        )
    tasks = _collapse_redundant_safari_launch(tasks)
    graph = TaskGraph(tasks=tasks, raw_text=raw_text, clarifications=clarifications, planner="llm")
    return finalize_graph(graph, context=context)
