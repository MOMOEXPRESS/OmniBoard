"""
Chat specialist — knows how to call the LLM connector.

WHY separate class: keeps streaming vs non-streaming policy out of HTTP routers.
"""

from __future__ import annotations

from typing import AsyncIterator, Dict, List, Optional

from app.agents.base import BaseAgent
from app.connectors.llm_base import LLMConnector


class ChatAgent(BaseAgent):
    """Wraps the configured `LLMConnector` (Ollama by default)."""

    name = "chat"

    def __init__(self, llm: LLMConnector) -> None:
        self._llm = llm

    async def on_event(self, event_type: str, payload: dict) -> None:  # noqa: ARG002
        """Reserved for future auto-logging / moderation hooks."""
        return None

    async def stream(
        self,
        messages: List[Dict[str, str]],
        model: Optional[str],
    ) -> AsyncIterator[str]:
        async for piece in self._llm.chat_stream(messages, model=model):
            yield piece

    async def complete(self, messages: List[Dict[str, str]], model: Optional[str]) -> str:
        return await self._llm.chat_complete(messages, model=model)
