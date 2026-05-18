"""
Automation specialist — reserved for LLM-proposed actions with extra policy.

v0.1 executes automation strictly through FastAPI routes; this agent is a seam
for validating structured action JSON in the future.
"""

from __future__ import annotations

from typing import Any, Dict

from app.agents.base import BaseAgent


class AutomationAgent(BaseAgent):
    name = "automation"

    async def on_event(self, event_type: str, payload: Dict[str, Any]) -> None:
        return None
