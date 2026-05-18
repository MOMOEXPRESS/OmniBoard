"""
LangChain composable helpers layered on top of Chroma memory.

WHY: demonstrates a minimal `Runnable` that can be expanded into full LCEL
chains without rewriting storage code.
"""

from __future__ import annotations

from langchain_core.runnables import RunnableLambda

from app.services import memory_service


def _context_block(query: str) -> str:
    hits = memory_service.query_memory(query=query, n_results=3)
    snippets = [h.get("document", "") for h in hits if h.get("document")]
    if not snippets:
        return ""
    return "\n".join(f"- {s}" for s in snippets)


def build_memory_snippets_runnable() -> RunnableLambda:
    """Return a Runnable that maps a raw user query → newline-separated context."""
    return RunnableLambda(lambda q: _context_block(str(q)))
