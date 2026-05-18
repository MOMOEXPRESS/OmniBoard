"""
Memory specialist — wraps Chroma helpers for orchestrator-friendly recall.

WHY: centralizes how much context we inject so tuning RAG behavior is local.
"""

from __future__ import annotations

from typing import Dict, List

from app.agents.base import BaseAgent
from app.services import memory_service


class MemoryAgent(BaseAgent):
    """Semantic recall agent — v0.1 uses simple top-k snippets."""

    name = "memory"

    async def on_event(self, event_type: str, payload: dict) -> None:  # noqa: ARG002
        return None

    def recall(self, query: str, *, n_results: int = 4) -> List[Dict]:
        return memory_service.query_memory(query=query, n_results=n_results)
