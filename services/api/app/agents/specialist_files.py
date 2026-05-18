"""
File intelligence specialist stub — links conceptually to `/files/*` routers.

Implementation today stays in `app/services/files_service.py`; this agent is a
registration point for future summarization / classification jobs.
"""

from __future__ import annotations

from typing import Any, Dict

from app.agents.base import BaseAgent


class FileIntelligenceStubAgent(BaseAgent):
    name = "file_intelligence"

    async def on_event(self, event_type: str, payload: Dict[str, Any]) -> None:  # noqa: ARG002
        return None
