"""
Thin helper for specialist-to-specialist style messages over the existing bus.

WHY: keeps envelope shape consistent without introducing a second message broker.
"""

from __future__ import annotations

from typing import Any, Dict

from app.events import types as event_types
from app.events.bus import EventBus


async def publish_agent_message(
    bus: EventBus,
    *,
    from_agent: str,
    to_agent: str | None,
    topic: str,
    payload: Dict[str, Any],
) -> None:
    envelope: Dict[str, Any] = {
        "from": from_agent,
        "to": to_agent,
        "topic": topic,
        "body": payload,
    }
    await bus.publish(event_types.AGENT_MESSAGE, envelope)
