"""
Conversation context for comprehension — prior user turns and derived search topics.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Sequence

from app.agents.reasoning.session_frame import SessionFrame, get_session_frame
from app.agents.reasoning.slot_sanitizer import extract_search_queries_from_text
from app.agents.tools.fast_actions import extract_raw_user_text
from app.core.config import get_settings


@dataclass(frozen=True)
class TurnContext:
    """Recent user-only turns + session frame for anaphora and LLM prompts."""

    prior_user_texts: tuple[str, ...] = ()
    conversation_id: Optional[str] = None
    session_frame: Optional[SessionFrame] = None

    @classmethod
    def from_messages(
        cls,
        messages: Sequence[Dict[str, Any]],
        *,
        current_text: str | None = None,
        max_turns: int | None = None,
        conversation_id: Optional[str] = None,
    ) -> TurnContext:
        settings = get_settings()
        limit = max_turns if max_turns is not None else settings.omniboard_comprehension_context_turns
        current = (current_text or "").strip()
        prior: List[str] = []
        for msg in reversed(messages):
            if msg.get("role") != "user":
                continue
            text = extract_raw_user_text(str(msg.get("content") or "")).strip()
            if not text:
                continue
            if current and text == current:
                continue
            prior.append(text)
            if len(prior) >= limit:
                break
        prior.reverse()
        frame = get_session_frame(conversation_id) if conversation_id else None
        return cls(
            prior_user_texts=tuple(prior),
            conversation_id=conversation_id,
            session_frame=frame,
        )

    def prior_search_queries(self) -> List[str]:
        """Search topics from prior turns and session frame."""
        seen: set[str] = set()
        out: List[str] = []
        if self.session_frame and self.session_frame.last_search_query.strip():
            q = self.session_frame.last_search_query.strip()
            seen.add(q.lower())
            out.append(q)
        for text in self.prior_user_texts:
            for q in extract_search_queries_from_text(text):
                key = q.lower()
                if key not in seen:
                    seen.add(key)
                    out.append(q)
        return out

    def frame_prompt_block(self) -> str:
        if self.session_frame is None:
            return ""
        block = self.session_frame.summary_for_prompt()
        if not block:
            return ""
        return f"\nSession memory (this conversation):\n{block}\n"
