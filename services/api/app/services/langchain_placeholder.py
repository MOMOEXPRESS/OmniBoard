"""Compatibility module — prefer `langchain_pipeline.py` for new code."""

from app.services.langchain_pipeline import build_memory_snippets_runnable

__all__ = ["build_memory_snippets_runnable"]
