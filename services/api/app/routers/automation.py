"""
Automation endpoints — sandboxed subprocess helpers.

WHY HTTP surface: Electron can trigger safe desktop actions without giving the
LLM raw shell access — always validate inputs here.
"""

from __future__ import annotations

from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from app.agents.deps import get_bus
from app.events import types as event_types
from app.events.bus import EventBus
from app.services import automation as automation_service

router = APIRouter(prefix="/automation", tags=["automation"])


class SafeCommandBody(BaseModel):
    argv: List[str] = Field(default_factory=list)
    timeout_sec: float = 8.0


class LaunchAppBody(BaseModel):
    app_id: str


@router.post("/safe-command")
async def safe_command(body: SafeCommandBody, bus: EventBus = Depends(get_bus)):
    try:
        out = automation_service.run_whitelisted_command(body.argv, timeout_sec=body.timeout_sec)
        await bus.publish(event_types.AUTOMATION_INVOKED, {"kind": "command", "argv0": body.argv[:1]})
        return {"stdout": out}
    except automation_service.AutomationError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/launch-app")
async def launch_app(body: LaunchAppBody, bus: EventBus = Depends(get_bus)):
    try:
        msg = automation_service.launch_desktop_app(body.app_id)
        await bus.publish(event_types.AUTOMATION_INVOKED, {"kind": "launch", "app_id": body.app_id})
        return {"status": msg}
    except automation_service.AutomationError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/allowed-actions-preview")
def preview(raw: Optional[str] = None):
    """Debug helper — shows parsed list from a JSON string (optional query)."""
    return {"actions": automation_service.parse_allowed_actions_json(raw)}
