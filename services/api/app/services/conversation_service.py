"""CRUD for conversation threads stored in SQLite."""

from __future__ import annotations

import threading
import uuid
from datetime import datetime
from typing import Any, List, Optional

# Cap thread history so long chats do not balloon Ollama prompts.
_MAX_LLM_MESSAGES = 40

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.conversation_models import Conversation, ConversationMessage
from app.services import memory_service


def list_conversations(db: Session, *, limit: int = 40) -> list[dict[str, Any]]:
    rows = (
        db.execute(select(Conversation).order_by(Conversation.updated_at.desc()).limit(limit))
        .scalars()
        .all()
    )
    return [
        {
            "id": r.id,
            "title": r.title,
            "created_at": r.created_at.isoformat() if r.created_at else None,
            "updated_at": r.updated_at.isoformat() if r.updated_at else None,
        }
        for r in rows
    ]


def create_conversation(db: Session, *, title: str = "New chat") -> dict[str, Any]:
    cid = str(uuid.uuid4())
    row = Conversation(id=cid, title=title[:256] or "New chat")
    db.add(row)
    db.commit()
    db.refresh(row)
    return {"id": row.id, "title": row.title, "created_at": row.created_at.isoformat(), "updated_at": row.updated_at.isoformat()}


def get_messages(db: Session, conversation_id: str) -> list[dict[str, Any]]:
    rows = (
        db.execute(
            select(ConversationMessage)
            .where(ConversationMessage.conversation_id == conversation_id)
            .order_by(ConversationMessage.created_at.asc())
        )
        .scalars()
        .all()
    )
    return [
        {
            "id": m.id,
            "role": m.role,
            "content": m.content,
            "created_at": m.created_at.isoformat() if m.created_at else None,
        }
        for m in rows
    ]


def append_message(
    db: Session,
    *,
    conversation_id: str,
    role: str,
    content: str,
    mirror_to_chroma: bool = True,
) -> dict[str, Any]:
    conv = db.get(Conversation, conversation_id)
    if not conv:
        raise ValueError("conversation_not_found")
    msg = ConversationMessage(conversation_id=conversation_id, role=role, content=content)
    db.add(msg)
    conv.updated_at = datetime.utcnow()
    if role == "user" and conv.title == "New chat" and content.strip():
        conv.title = content.strip()[:80]
    db.commit()
    db.refresh(msg)
    if mirror_to_chroma and role in {"user", "assistant"} and content.strip():
        _mirror_chat_memory_async(content.strip(), conversation_id, role)
    return {
        "id": msg.id,
        "role": msg.role,
        "content": msg.content,
        "created_at": msg.created_at.isoformat() if msg.created_at else None,
    }


def _mirror_chat_memory_async(text: str, conversation_id: str, role: str) -> None:
    """Persist chat lines to Chroma off the request thread — must not block streaming."""

    def _run() -> None:
        try:
            from app.agents.reasoning.fast_path import is_trivial_message

            if role == "user" and is_trivial_message(text):
                return
            memory_service.add_memory(
                text=text,
                kind="chat",
                metadata={"conversation_id": conversation_id, "role": role},
            )
        except Exception:  # noqa: BLE001 — Chroma must not break chat persistence
            pass

    threading.Thread(target=_run, daemon=True, name="chroma-mirror").start()


def build_llm_messages(db: Session, conversation_id: str) -> List[dict[str, str]]:
    """Raw thread history — system prompt is added by ReasoningTurnEngine on first turn."""
    rows = get_messages(db, conversation_id)
    out: List[dict[str, str]] = []
    for row in rows:
        if row["role"] in {"user", "assistant", "system"}:
            out.append({"role": row["role"], "content": row["content"]})
    if len(out) > _MAX_LLM_MESSAGES:
        out = out[-_MAX_LLM_MESSAGES:]
    return out


def delete_conversation(db: Session, conversation_id: str) -> bool:
    conv = db.get(Conversation, conversation_id)
    if not conv:
        return False
    db.delete(conv)
    db.commit()
    return True
