"""
Asyncio-native in-process event bus.

WHY: multi-agent coordination starts simple (pub/sub) before you graduate to
Redis/NATS. Handlers are async callables executed as background tasks so HTTP
handlers stay responsive.
"""

from __future__ import annotations

import asyncio
import logging
from collections import defaultdict
from typing import Any, Awaitable, Callable, DefaultDict, Dict, List

logger = logging.getLogger(__name__)

EventHandler = Callable[[str, Dict[str, Any]], Awaitable[None]]


class EventBus:
    """Subscribe to logical event names; publish dict payloads to all listeners."""

    def __init__(self) -> None:
        self._subs: DefaultDict[str, List[EventHandler]] = defaultdict(list)
        self._lock = asyncio.Lock()

    def subscribe(self, event_type: str, handler: EventHandler) -> None:
        """Register a handler — duplicates allowed (useful for debugging taps)."""
        self._subs[event_type].append(handler)

    async def publish(self, event_type: str, payload: Dict[str, Any]) -> None:
        """Fan-out to subscribers; each handler runs in its own asyncio task."""
        handlers = list(self._subs.get(event_type, []))
        for handler in handlers:

            async def _run(h: EventHandler = handler) -> None:
                try:
                    await h(event_type, payload)
                except Exception:  # noqa: BLE001 — bus must not crash publishers
                    logger.exception("event handler failed event=%s", event_type)

            asyncio.create_task(_run())
