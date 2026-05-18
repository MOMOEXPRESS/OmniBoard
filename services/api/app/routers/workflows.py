"""Workflow suggestions — hints surfaced to the UI; never auto-executes."""

from __future__ import annotations

import logging
from typing import Any, Dict, Optional

from fastapi import APIRouter, Body, Depends, Request
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.agents.deps import get_bus
from app.db.session import get_db
from app.events import types as event_types
from app.events.bus import EventBus

router = APIRouter(prefix="/workflows", tags=["workflows"])
logger = logging.getLogger(__name__)


@router.get("/suggestions")
def suggestions(request: Request, db: Session = Depends(get_db), limit: int = 5) -> Dict[str, Any]:
    engine = getattr(request.app.state, "workflow_engine", None)
    if engine is None:
        return {"patterns": [], "pending": None}
    return {"patterns": engine.suggestions(db, limit=limit), "pending": engine.pending(db)}


class DismissBody(BaseModel):
    pattern_hash: Optional[str] = Field(default=None, max_length=64)


@router.post("/suggestions/dismiss")
def dismiss(
    request: Request,
    db: Session = Depends(get_db),
    body: DismissBody = Body(default_factory=DismissBody),
) -> Dict[str, Any]:
    engine = getattr(request.app.state, "workflow_engine", None)
    if engine is None:
        return {"ok": False}
    engine.dismiss_pending(db, pattern_hash=body.pattern_hash)
    return {"ok": True}


class AcceptBody(BaseModel):
    pattern_hash: Optional[str] = Field(default=None, max_length=64)


@router.post("/suggestions/accept")
async def accept_suggestion(
    request: Request,
    body: AcceptBody = Body(default_factory=AcceptBody),
    db: Session = Depends(get_db),
    bus: EventBus = Depends(get_bus),
) -> Dict[str, Any]:
    engine = getattr(request.app.state, "workflow_engine", None)
    if engine is None:
        return {"ok": False}
    pending = engine.pending(db)
    engine.dismiss_pending(db, pattern_hash=body.pattern_hash)
    await bus.publish(
        event_types.WORKFLOW_SUGGESTION_ACCEPTED,
        {"pattern_hash": body.pattern_hash or (pending or {}).get("pattern_hash"), "steps": (pending or {}).get("steps")},
    )
    logger.info(
        "workflow_suggestion_accepted",
        extra={"event": "workflow_suggestion_accepted", "pattern_hash": body.pattern_hash},
    )
    return {"ok": True, "status": "accepted"}
