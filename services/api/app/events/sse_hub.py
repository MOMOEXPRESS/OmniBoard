"""
Server-Sent Events fan-out for overlay / UI live status.

WHY: EventBus is in-process; SSE bridges bus events to Electron without polling.
"""

from __future__ import annotations

import asyncio
import contextlib
import json
import logging
from typing import Any, AsyncIterator, Dict, List, Set

logger = logging.getLogger(__name__)


class SseHub:
    """Broadcast JSON payloads to all connected `/events/stream` clients."""

    def __init__(self) -> None:
        self._queues: Set[asyncio.Queue[Dict[str, Any]]] = set()
        self._lock = asyncio.Lock()

    async def register(self) -> asyncio.Queue[Dict[str, Any]]:
        q: asyncio.Queue[Dict[str, Any]] = asyncio.Queue(maxsize=256)
        async with self._lock:
            self._queues.add(q)
        return q

    async def unregister(self, q: asyncio.Queue[Dict[str, Any]]) -> None:
        async with self._lock:
            self._queues.discard(q)

    async def broadcast(self, payload: Dict[str, Any]) -> None:
        async with self._lock:
            targets: List[asyncio.Queue[Dict[str, Any]]] = list(self._queues)
        for q in targets:
            try:
                q.put_nowait(payload)
            except asyncio.QueueFull:
                try:
                    q.get_nowait()
                except asyncio.QueueEmpty:
                    pass
                with contextlib.suppress(asyncio.QueueFull):
                    q.put_nowait(payload)

    async def stream(self) -> AsyncIterator[str]:
        """Yield SSE-formatted lines for one client."""
        q = await self.register()
        try:
            yield ": connected\n\n"
            while True:
                try:
                    item = await asyncio.wait_for(q.get(), timeout=25.0)
                except asyncio.TimeoutError:
                    yield ": ping\n\n"
                    continue
                yield f"data: {json.dumps(item, ensure_ascii=False)}\n\n"
        finally:
            await self.unregister(q)
