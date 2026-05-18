"""Resolve the active LLM connector from settings."""

from __future__ import annotations

from app.connectors.llm_base import LLMConnector
from app.connectors.mlx_connector import MLXConnector
from app.connectors.ollama_connector import OllamaConnector
from app.services import llm_runtime


def get_llm_connector() -> LLMConnector:
    if llm_runtime.active_engine_name() == "mlx":
        return MLXConnector()
    return OllamaConnector()
