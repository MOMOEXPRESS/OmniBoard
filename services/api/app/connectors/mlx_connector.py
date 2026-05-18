"""MLX-LM-backed `LLMConnector` — primary on Apple Silicon."""

from __future__ import annotations

from typing import AsyncIterator, Dict, List, Optional

from app.connectors.llm_base import LLMConnector
from app.services import llm_runtime


class MLXConnector(LLMConnector):
    async def chat_stream(
        self,
        messages: List[Dict[str, str]],
        *,
        model: Optional[str] = None,
    ) -> AsyncIterator[str]:
        async for piece in llm_runtime.chat_stream(messages, model=model):
            yield piece

    async def chat_complete(
        self,
        messages: List[Dict[str, str]],
        *,
        model: Optional[str] = None,
    ) -> str:
        return await llm_runtime.chat_complete(messages, model=model)
