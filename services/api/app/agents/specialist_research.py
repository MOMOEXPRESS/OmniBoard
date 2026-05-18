"""
Research specialist — reserved for future background research tasks.

Does not call the LLM on every chat turn (that doubled latency/cost with no UI surface).
Enable `OMNIBOARD_RESEARCH_AGENT_ENABLED` only when a consumer reads research output.
"""

from __future__ import annotations

import logging
from typing import Any, Dict

from app.agents.base import BaseAgent
from app.core.config import get_settings
from app.events import types as event_types

logger = logging.getLogger(__name__)


class ResearchStubAgent(BaseAgent):
    name = "research"

    async def on_event(self, event_type: str, payload: Dict[str, Any]) -> None:
        if event_type != event_types.CHAT_COMPLETED:
            return
        settings = get_settings()
        if not settings.omniboard_research_agent_enabled:
            return
        excerpt = str(payload.get("last_user_excerpt") or "").strip()
        if not excerpt:
            return
        logger.debug("research_stub_skip_llm excerpt_len=%s", len(excerpt))
