"""Per-request conversation id for session frame + comprehension."""

from __future__ import annotations

from contextvars import ContextVar, Token
from typing import Optional

_conversation_id: ContextVar[Optional[str]] = ContextVar("omniboard_conversation_id", default=None)


def set_conversation_id(conversation_id: Optional[str]) -> Token:
    return _conversation_id.set((conversation_id or "").strip() or None)


def reset_conversation_id(token: Token) -> None:
    _conversation_id.reset(token)


def get_conversation_id() -> Optional[str]:
    return _conversation_id.get()
