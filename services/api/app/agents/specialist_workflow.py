"""
Workflow specialist stub — reserved for DAG / checklist automations.

v0.1: subscribe-only hook; implement orchestration without duplicating routers.
"""

from __future__ import annotations

from typing import Any, Dict

from app.agents.base import BaseAgent


class WorkflowStubAgent(BaseAgent):
    name = "workflow"

    async def on_event(self, event_type: str, payload: Dict[str, Any]) -> None:  # noqa: ARG002
        return None
