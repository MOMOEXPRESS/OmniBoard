"""Fast/slow model selection for chat — optional smaller model for light turns."""

from __future__ import annotations

from typing import Optional

from app.agents.reasoning.fast_path import is_action_request, is_trivial_message
from app.core.config import get_settings


def select_chat_model(
    raw_user: str,
    explicit_model: Optional[str] = None,
) -> Optional[str]:
    """
    When OMNIBOARD_FAST_MODEL is set, route short non-action chitchat to the fast model.
    Explicit model from the client always wins.
    """
    if explicit_model:
        return explicit_model
    fast = (get_settings().omniboard_fast_model or "").strip()
    if not fast:
        return None
    text = (raw_user or "").strip()
    if not text or is_action_request(text):
        return None
    if is_trivial_message(text):
        return fast
    if len(text) <= 120 and text.count(" ") <= 18:
        return fast
    return None
