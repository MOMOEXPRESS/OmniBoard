"""
Base agent protocol — all agents share a name + async handle hook.

WHY: gives beginners a familiar OO seam while staying lightweight (no heavy
framework) until you need LangGraph-style graphs.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any, Dict


class BaseAgent(ABC):
    """Minimal agent contract used by the orchestrator for logging/extensions."""

    name: str = "base"

    @abstractmethod
    async def on_event(self, event_type: str, payload: Dict[str, Any]) -> None:
        """Receive bus notifications — default agents mostly no-op here in v0.1."""
        raise NotImplementedError
