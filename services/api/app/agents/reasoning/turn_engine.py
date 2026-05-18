"""
Prepare message lists for the LLM using OpenHuman turn patterns.

1. Stable system prompt on first turn only (KV-cache friendly).
2. Per-turn memory + intent on the latest user message.
3. Optional compaction via TokenJuice-style helper.
"""

from __future__ import annotations

import logging
from typing import List

from app.agents.reasoning.fast_path import FAST_SYSTEM, is_action_request, is_trivial_message
from app.agents.reasoning.intent_router import format_intent_block
from app.agents.reasoning.memory_context import inject_into_last_user
from app.agents.reasoning.prompt_builder import (
    PROMPT_MARKER,
    build_system_prompt,
    is_omniboard_system_message,
)
from app.core.config import get_settings

logger = logging.getLogger(__name__)


class ReasoningTurnEngine:
    """Transforms raw conversation history into model-ready messages."""

    def enabled(self) -> bool:
        return get_settings().omniboard_reasoning_enabled

    def prepare(self, messages: List[dict[str, str]]) -> List[dict[str, str]]:
        if not self.enabled():
            return messages
        if not messages:
            return messages

        out: List[dict[str, str]] = [dict(m) for m in messages]

        # First turn: inject full system prompt if not already present.
        has_system = out and out[0].get("role") == "system" and is_omniboard_system_message(
            out[0].get("content", "")
        )
        if not has_system and not any(is_omniboard_system_message(m.get("content", "")) for m in out):
            out.insert(0, {"role": "system", "content": build_system_prompt()})
        elif out and out[0].get("role") == "system" and not is_omniboard_system_message(
            out[0].get("content", "")
        ):
            # Replace legacy generic system line once.
            out[0] = {"role": "system", "content": build_system_prompt()}

        last_user = ""
        for m in reversed(out):
            if m.get("role") == "user":
                last_user = m.get("content", "")
                break
        if not last_user:
            return out

        raw_user = last_user
        if "\n\n---\n\n" in raw_user and raw_user.startswith("["):
            raw_user = raw_user.split("\n\n---\n\n", 1)[-1]

        if is_trivial_message(raw_user):
            if out and out[0].get("role") == "system":
                out[0] = {"role": "system", "content": f"{PROMPT_MARKER}\n\n{FAST_SYSTEM}"}
            else:
                out.insert(0, {"role": "system", "content": f"{PROMPT_MARKER}\n\n{FAST_SYSTEM}"})
            return out

        intent_block = format_intent_block(raw_user)
        if not is_action_request(raw_user):
            out = inject_into_last_user(out, raw_user)
        for i in range(len(out) - 1, -1, -1):
            if out[i].get("role") == "user":
                content = out[i]["content"]
                if intent_block not in content:
                    out[i] = {
                        "role": "user",
                        "content": f"{intent_block}\n\n---\n\n{content}",
                    }
                break

        return out
