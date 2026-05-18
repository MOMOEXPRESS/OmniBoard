"""
Memory role specialist — thin wrapper over the existing `MemoryAgent`.

WHY: gives the orchestrator a stable roster slot named for the product roadmap
without instantiating a second Chroma client.
"""

from __future__ import annotations

from typing import Any, Dict

from app.agents.base import BaseAgent
from app.agents.memory_agent import MemoryAgent


class MemoryRoleAgent(BaseAgent):
    """Delegates semantic recall work to the canonical `MemoryAgent` instance."""

    name = "role_memory"

    def __init__(self, memory: MemoryAgent) -> None:
        self._memory = memory

    async def on_event(self, event_type: str, payload: Dict[str, Any]) -> None:
        await self._memory.on_event(event_type, payload)
