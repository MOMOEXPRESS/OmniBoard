"""
Comprehension preview — planned tasks and slots without executing tools.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field

from fastapi import APIRouter

from app.agents.reasoning.session_context import reset_conversation_id, set_conversation_id
from app.agents.reasoning.session_frame import get_session_frame
from app.agents.reasoning.task_pipeline import preview_graph

router = APIRouter(prefix="/comprehension", tags=["comprehension"])


class PreviewMessage(BaseModel):
    role: str
    content: str


class PreviewRequest(BaseModel):
    text: str = Field(..., min_length=1)
    messages: List[PreviewMessage] = Field(default_factory=list)
    conversation_id: Optional[str] = None


@router.post("/preview")
async def comprehension_preview(body: PreviewRequest) -> Dict[str, Any]:
    """Return TaskGraph plan for debugging voice/chat understanding."""
    msg_rows: List[Dict[str, Any]] = [{"role": m.role, "content": m.content} for m in body.messages]
    token = set_conversation_id(body.conversation_id)
    try:
        graph, planner = await preview_graph(body.text, messages=msg_rows)
    finally:
        reset_conversation_id(token)
    frame = get_session_frame(body.conversation_id) if body.conversation_id else None
    return {
        "planner": planner,
        "conversation_id": body.conversation_id,
        "session_frame": {
            "last_search_query": frame.last_search_query,
            "last_app_launched": frame.last_app_launched,
            "last_reminder_title": frame.last_reminder_title,
            "last_note_title": frame.last_note_title,
        }
        if frame
        else None,
        "raw_text": graph.raw_text,
        "task_count": len(graph.tasks),
        "min_confidence": graph.min_confidence,
        "tasks": [
            {
                "id": t.id,
                "intent": t.intent,
                "tool": t.tool,
                "arguments": t.arguments,
                "confidence": t.confidence,
                "segment_text": t.segment_text,
            }
            for t in graph.tasks
        ],
        "clarifications": graph.clarifications,
    }
