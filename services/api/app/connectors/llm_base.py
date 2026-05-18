"""
Abstract LLM connector — swap Ollama for another local HTTP runtime later.

WHY an interface: tests can stub the connector; production wires Ollama HTTP.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any, AsyncIterator, Dict, List, Optional


class LLMConnector(ABC):
    """Minimal chat surface used by `ChatAgent` / `OrchestratorAgent`."""

    @abstractmethod
    async def chat_stream(
        self,
        messages: List[Dict[str, str]],
        *,
        model: Optional[str] = None,
    ) -> AsyncIterator[str]:
        """Yield incremental assistant text chunks."""
        raise NotImplementedError

    @abstractmethod
    async def chat_complete(
        self,
        messages: List[Dict[str, str]],
        *,
        model: Optional[str] = None,
    ) -> str:
        """Return full assistant text (non-streaming)."""
        raise NotImplementedError
