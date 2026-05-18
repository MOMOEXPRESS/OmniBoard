"""Process-wide EventBus handle for sync code paths (e.g. observation logging)."""

from __future__ import annotations

from typing import TYPE_CHECKING, Optional

if TYPE_CHECKING:
    from app.events.bus import EventBus

_bus: Optional["EventBus"] = None


def set_runtime_event_bus(bus: "EventBus") -> None:
    global _bus
    _bus = bus


def get_runtime_event_bus() -> Optional["EventBus"]:
    return _bus
