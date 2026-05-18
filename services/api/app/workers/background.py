"""
Background task queue — thin wrapper around `asyncio.create_task`.

WHY: gives you a single place to attach observability (logging, metrics) for
fire-and-forget work triggered by agents (memory indexing, telemetry, etc.).
"""

from __future__ import annotations

import asyncio
import logging
from typing import Any, Coroutine, Dict, Set

logger = logging.getLogger(__name__)


class BackgroundQueue:
    """Track background tasks so exceptions can be logged."""

    def __init__(self) -> None:
        self._tasks: Set[asyncio.Task[Any]] = set()
        self._meta: Dict[int, Dict[str, Any]] = {}

    def submit(
        self,
        coro: Coroutine[Any, Any, Any],
        *,
        name: str | None = None,
        priority: int = 0,
    ) -> asyncio.Task[Any]:
        task = asyncio.create_task(coro, name=name)
        self._tasks.add(task)
        self._meta[id(task)] = {"priority": priority, "name": name}

        def _done(t: asyncio.Task[Any]) -> None:
            self._tasks.discard(t)
            self._meta.pop(id(t), None)
            if t.cancelled():
                return
            exc = t.exception()
            if exc:
                logger.exception("background task failed", exc_info=exc)

        task.add_done_callback(_done)
        return task

    def snapshot(self) -> list[dict[str, Any]]:
        out: list[dict[str, Any]] = []
        for t in self._tasks:
            meta = self._meta.get(id(t), {})
            out.append(
                {
                    "name": t.get_name(),
                    "priority": meta.get("priority", 0),
                    "done": t.done(),
                }
            )
        out.sort(key=lambda x: int(x.get("priority") or 0), reverse=True)
        return out
