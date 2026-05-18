"""
In-memory ring buffer of recent bus events for lightweight UI polling.

WHY separate module: avoids widening `EventBus` while keeping `/events/recent` cheap.
"""

from __future__ import annotations

import time
from collections import deque
from threading import Lock
from typing import Any, Deque, Dict, List


class RecentEventsBuffer:
    def __init__(self, maxlen: int = 100) -> None:
        self._items: Deque[Dict[str, Any]] = deque(maxlen=maxlen)
        self._lock = Lock()

    def push(self, event_type: str, payload: Dict[str, Any]) -> None:
        with self._lock:
            self._items.append(
                {
                    "event_type": event_type,
                    "payload": payload,
                    "ts": time.time(),
                }
            )

    def list_recent(self, limit: int = 20) -> List[Dict[str, Any]]:
        with self._lock:
            return list(self._items)[-limit:]
