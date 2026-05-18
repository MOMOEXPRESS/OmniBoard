"""Action cards for Phase 3 UI — one card per planned or completed tool."""

from __future__ import annotations

import uuid
from typing import Any, Dict, Optional

from app.agents.reasoning.aggregator import line_for_result
from app.agents.reasoning.task_graph import PlannedTask, TaskRunResult
from app.events import types as event_types
from app.events.bus import EventBus


def _card_id(task_id: str, *, suffix: str = "") -> str:
    base = (task_id or uuid.uuid4().hex[:8]).strip()
    return f"{base}{suffix}"


def card_title_for_task(task: PlannedTask) -> str:
    tool = task.tool
    args = task.arguments or {}
    if tool == "safari_search":
        return str(args.get("query") or "Web search")
    if tool == "launch_app":
        return f"Open {args.get('app_id') or 'app'}"
    if tool == "reminders_add":
        return str(args.get("title") or "Reminder")
    if tool == "notes_create":
        return str(args.get("title") or args.get("body") or "Note")[:80]
    if tool == "maps_directions":
        return f"Directions to {args.get('destination') or '…'}"
    if tool == "maps_open":
        return str(args.get("query") or "Maps")
    if tool == "contacts_search":
        return f"Contacts: {args.get('query') or '…'}"
    if tool == "calendar_list_events":
        return "Calendar"
    if tool == "reminders_list":
        return "Reminders"
    return tool.replace("_", " ")


async def emit_action_card(
    bus: Optional[EventBus],
    *,
    card_id: str,
    kind: str,
    tool: str,
    title: str,
    detail: str = "",
    ok: Optional[bool] = None,
    phase: str = "working",
) -> None:
    if bus is None:
        return
    await bus.publish(
        event_types.UI_ACTION_CARD,
        {
            "id": card_id,
            "kind": kind,
            "tool": tool,
            "title": (title or "")[:200],
            "detail": (detail or "")[:400],
            "ok": ok,
            "phase": phase,
        },
    )


async def emit_plan_cards(bus: Optional[EventBus], tasks: list[PlannedTask]) -> None:
    for task in tasks:
        await emit_action_card(
            bus,
            card_id=_card_id(task.id),
            kind="planned",
            tool=task.tool,
            title=card_title_for_task(task),
            phase="thinking",
        )


async def emit_result_cards(
    bus: Optional[EventBus],
    tasks: list[PlannedTask],
    results: list[TaskRunResult],
) -> None:
    by_id = {r.task_id: r for r in results}
    for task in tasks:
        run = by_id.get(task.id)
        if run is None:
            continue
        detail = line_for_result(task, run)
        await emit_action_card(
            bus,
            card_id=_card_id(task.id),
            kind="done" if run.ok else "failed",
            tool=task.tool,
            title=card_title_for_task(task),
            detail=detail,
            ok=run.ok,
            phase="idle" if run.ok else "error",
        )
