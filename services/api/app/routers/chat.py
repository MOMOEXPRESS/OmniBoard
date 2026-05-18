"""
Chat completion — orchestrator → Ollama connector.

WHY a backend proxy: keeps secrets off the renderer, centralizes logging, and
routes all LLM traffic through the multi-agent orchestrator.
"""

from __future__ import annotations

from typing import AsyncIterator, Dict, List, Literal, Optional

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.agents.deps import get_orchestrator
from app.agents.orchestrator import OrchestratorAgent
from app.db.session import get_db
from app.observation.log import log_event

router = APIRouter(prefix="/chat", tags=["chat"])


class ChatMessage(BaseModel):
    role: Literal["system", "user", "assistant"]
    content: str


class ChatRequest(BaseModel):
    messages: List[ChatMessage] = Field(default_factory=list)
    model: Optional[str] = None
    stream: bool = True


def _as_dicts(messages: List[ChatMessage]) -> List[Dict[str, str]]:
    return [{"role": m.role, "content": m.content} for m in messages]


@router.post("")
async def chat(
    req: ChatRequest,
    request: Request,
    orchestrator: OrchestratorAgent = Depends(get_orchestrator),
    db: Session = Depends(get_db),
):
    if not req.messages:
        raise HTTPException(status_code=400, detail={"code": "bad_request", "message": "messages required"})
    payload = _as_dicts(req.messages)
    workflow = getattr(request.app.state, "workflow_engine", None)
    last_user = next((m.content for m in reversed(req.messages) if m.role == "user"), "")
    log_event(
        db,
        "chat_turn",
        {"messages": len(req.messages), "stream": req.stream, "user_excerpt": last_user[:200]},
    )
    if workflow is not None:
        try:
            workflow.record_step(db, "chat_turn")
        except Exception:  # noqa: BLE001
            pass
    if req.stream:

        async def gen() -> AsyncIterator[bytes]:
            async for piece in orchestrator.stream_chat(payload, model=req.model):
                yield piece.encode("utf-8")

        return StreamingResponse(gen(), media_type="text/plain; charset=utf-8")
    text = await orchestrator.complete_chat(payload, model=req.model)
    return {"content": text}
