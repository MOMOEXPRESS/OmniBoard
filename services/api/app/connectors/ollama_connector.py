"""
Ollama-backed `LLMConnector` implementation.

WHY separate file: keeps HTTP details out of orchestration logic and matches the
architecture requirement for a pluggable API connector.
"""

from __future__ import annotations

from typing import AsyncIterator, Dict, List, Optional

from app.connectors.llm_base import LLMConnector
from app.services import ollama as ollama_http


class OllamaConnector(LLMConnector):
    """Thin adapter over `app.services.ollama` httpx helpers."""

    async def chat_stream(
        self,
        messages: List[Dict[str, str]],
        *,
        model: Optional[str] = None,
    ) -> AsyncIterator[str]:
        async for piece in ollama_http.ollama_chat_stream(messages, model=model):
            yield piece

    async def chat_complete(
        self,
        messages: List[Dict[str, str]],
        *,
        model: Optional[str] = None,
    ) -> str:
        return await ollama_http.ollama_chat_complete(messages, model=model)
