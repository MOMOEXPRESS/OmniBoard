"""
System context specialist stub — future host for OS / device metadata policy.

Keep OS probing out of hot HTTP paths until there is a clear privacy model.
"""

from __future__ import annotations

from typing import Any, Dict

from app.agents.base import BaseAgent


class SystemContextStubAgent(BaseAgent):
    name = "system_context"

    async def on_event(self, event_type: str, payload: Dict[str, Any]) -> None:  # noqa: ARG002
        return None
