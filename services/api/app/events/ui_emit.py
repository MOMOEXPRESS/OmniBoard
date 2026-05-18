"""Publish human-readable status for overlay captions."""

from __future__ import annotations

from typing import Optional

from app.events import types as event_types
from app.events.bus import EventBus
from app.events.holder import get_runtime_event_bus


async def emit_ui_status(
    bus: EventBus,
    message: str,
    *,
    phase: str = "working",
) -> None:
    text = (message or "").strip()
    if not text:
        return
    await bus.publish(
        event_types.UI_STATUS,
        {"message": text, "phase": phase},
    )


async def emit_ui_status_runtime(message: str, *, phase: str = "working") -> None:
    bus: Optional[EventBus] = get_runtime_event_bus()
    if bus is None:
        return
    await emit_ui_status(bus, message, phase=phase)
