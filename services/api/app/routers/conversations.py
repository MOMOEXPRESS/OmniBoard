"""
Conversation threads — persistent chat sessions with streaming replies.

WHY separate from `/chat`: threads own SQLite history; `/chat` remains a thin
escape hatch for stateless calls.
"""

from __future__ import annotations

from typing import AsyncIterator, List, Literal, Optional

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.agents.deps import get_orchestrator
from app.agents.orchestrator import OrchestratorAgent
from app.agents.reasoning.session_context import reset_conversation_id, set_conversation_id
from app.db.session import get_db
from app.observation.log import log_event
from app.models.conversation_models import Conversation
from app.services import conversation_service as conv_svc

router = APIRouter(prefix="/conversations", tags=["conversations"])


class CreateConversationBody(BaseModel):
    title: str = Field(default="New chat", max_length=256)


class AppendMessageBody(BaseModel):
    role: Literal["user", "assistant", "system"]
    content: str = Field(min_length=1, max_length=100_000)


class SendBody(BaseModel):
    content: str = Field(min_length=1, max_length=100_000)
    model: Optional[str] = None
    stream: bool = True


@router.get("")
def list_conversations(db: Session = Depends(get_db), limit: int = 40):
    return conv_svc.list_conversations(db, limit=limit)


@router.post("")
def create_conversation(body: CreateConversationBody, db: Session = Depends(get_db)):
    return conv_svc.create_conversation(db, title=body.title)


@router.get("/{conversation_id}/messages")
def get_messages(conversation_id: str, db: Session = Depends(get_db)):
    if not db.get(Conversation, conversation_id):
        raise HTTPException(status_code=404, detail="conversation_not_found")
    return conv_svc.get_messages(db, conversation_id)


@router.post("/{conversation_id}/messages")
def append_message(conversation_id: str, body: AppendMessageBody, db: Session = Depends(get_db)):
    try:
        return conv_svc.append_message(db, conversation_id=conversation_id, role=body.role, content=body.content)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.delete("/{conversation_id}")
def delete_conversation(conversation_id: str, db: Session = Depends(get_db)):
    if not conv_svc.delete_conversation(db, conversation_id):
        raise HTTPException(status_code=404, detail="conversation_not_found")
    return {"ok": True}


@router.post("/{conversation_id}/send")
async def send_in_conversation(
    conversation_id: str,
    body: SendBody,
    request: Request,
    orchestrator: OrchestratorAgent = Depends(get_orchestrator),
    db: Session = Depends(get_db),
):
    if not db.get(Conversation, conversation_id):
        raise HTTPException(status_code=404, detail="conversation_not_found")

    conv_svc.append_message(db, conversation_id=conversation_id, role="user", content=body.content)
    log_event(db, "chat_turn", {"conversation_id": conversation_id, "stream": body.stream, "chars": len(body.content)})

    messages = conv_svc.build_llm_messages(db, conversation_id)

    if body.stream:

        async def gen() -> AsyncIterator[bytes]:
            token = set_conversation_id(conversation_id)
            parts: list[str] = []
            try:
                async for piece in orchestrator.stream_chat(messages, model=body.model):
                    parts.append(piece)
                    yield piece.encode("utf-8")
            except Exception as exc:  # noqa: BLE001 — surface LLM/Ollama errors to the client
                err = f"Error: {exc}"[:800]
                parts.append(err)
                yield err.encode("utf-8")
            finally:
                reset_conversation_id(token)
            full = "".join(parts)
            if full.strip():
                conv_svc.append_message(
                    db,
                    conversation_id=conversation_id,
                    role="assistant",
                    content=full,
                    mirror_to_chroma=True,
                )

        return StreamingResponse(gen(), media_type="text/plain; charset=utf-8")

    token = set_conversation_id(conversation_id)
    try:
        text = await orchestrator.complete_chat(messages, model=body.model)
    finally:
        reset_conversation_id(token)
    conv_svc.append_message(db, conversation_id=conversation_id, role="assistant", content=text)
    return {"content": text}
