"""Session frame — what the assistant last did in a conversation thread."""

from __future__ import annotations

from dataclasses import asdict
from typing import Any, Dict

from fastapi import APIRouter

from app.agents.reasoning.session_frame import clear_session_frame, get_session_frame

router = APIRouter(prefix="/session", tags=["session"])


@router.get("/{conversation_id}/frame")
def read_session_frame(conversation_id: str) -> Dict[str, Any]:
    frame = get_session_frame(conversation_id)
    return {"conversation_id": conversation_id, "frame": asdict(frame)}


@router.delete("/{conversation_id}/frame")
def reset_session_frame(conversation_id: str) -> Dict[str, bool]:
    clear_session_frame(conversation_id)
    return {"ok": True}
