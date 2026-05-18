"""
Automation role specialist — delegates to the existing `AutomationAgent`.
"""

from __future__ import annotations

from typing import Any, Dict

from app.agents.automation_agent import AutomationAgent
from app.agents.base import BaseAgent


class AutomationRoleAgent(BaseAgent):
    name = "role_automation"

    def __init__(self, automation: AutomationAgent) -> None:
        self._automation = automation

    async def on_event(self, event_type: str, payload: Dict[str, Any]) -> None:
        await self._automation.on_event(event_type, payload)
