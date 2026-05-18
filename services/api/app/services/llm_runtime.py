"""
Unified LLM dispatch — MLX-LM when possible, Ollama otherwise.

`OMNIBOARD_INFERENCE_ENGINE=auto` (default): Apple Silicon + mlx-lm → MLX;
Intel Mac / Linux / missing package → Ollama.
"""

from __future__ import annotations

from typing import Any, AsyncIterator, Dict, List, Optional

from app.core.config import get_settings
from app.core.platform import is_apple_silicon, is_intel_mac
from app.services import mlx_lm_service
from app.services import ollama as ollama_http


def _resolve_configured_engine() -> str:
    settings = get_settings()
    engine = (settings.omniboard_inference_engine or "auto").strip().lower()
    if engine == "auto":
        if is_apple_silicon() and mlx_lm_service.mlx_available():
            return "mlx"
        return "ollama"
    if engine == "mlx":
        if mlx_lm_service.mlx_available():
            return "mlx"
        return "ollama"
    if engine in {"ollama", "mlx"}:
        return engine
    return "ollama"


def _using_remote_ollama() -> bool:
    return bool((get_settings().omniboard_inference_remote_url or "").strip())


def _local_engine_name() -> str:
    return _resolve_configured_engine()


def active_engine_name() -> str:
    if _using_remote_ollama():
        return "remote"
    return _local_engine_name()


def inference_fallback_reason() -> str | None:
    """Human-readable hint when configured MLX is not active."""
    settings = get_settings()
    remote = (settings.omniboard_inference_remote_url or "").strip()
    if remote:
        return f"Using LAN inference at {remote.rstrip('/')}"
    configured = (settings.omniboard_inference_engine or "auto").strip().lower()
    if configured not in {"mlx", "auto"}:
        return None
    if _local_engine_name() == "mlx":
        return None
    if is_intel_mac():
        return (
            "MLX-LM requires Apple Silicon (M1/M2/M3). "
            "This Mac is Intel — using Ollama. Install: https://ollama.com"
        )
    if configured == "mlx" and not mlx_lm_service.mlx_available():
        return "mlx-lm is not installed — using Ollama. On Apple Silicon: pip install mlx-lm"
    if configured == "auto" and is_apple_silicon() and not mlx_lm_service.mlx_available():
        return "Apple Silicon detected but mlx-lm missing — using Ollama"
    return None


def use_ollama_for_tool_rounds() -> bool:
    """Ollama native tool_calls when MLX is primary but tools need a host."""
    settings = get_settings()
    if _using_remote_ollama():
        return True
    if _local_engine_name() != "mlx":
        return True
    return settings.omniboard_mlx_use_ollama_tool_rounds


async def chat_stream(
    messages: List[Dict[str, Any]],
    *,
    model: Optional[str] = None,
) -> AsyncIterator[str]:
    if _using_remote_ollama() or _local_engine_name() != "mlx":
        async for piece in ollama_http.ollama_chat_stream(messages, model=model):
            yield piece
        return
    async for piece in mlx_lm_service.mlx_chat_stream(messages, model=model):
        yield piece


async def chat_complete(
    messages: List[Dict[str, Any]],
    *,
    model: Optional[str] = None,
) -> str:
    if _using_remote_ollama() or _local_engine_name() != "mlx":
        return await ollama_http.ollama_chat_complete(messages, model=model)
    return await mlx_lm_service.mlx_chat_complete(messages, model=model)


async def chat_round(
    messages: List[Dict[str, Any]],
    *,
    model: Optional[str] = None,
    tools: Optional[List[Dict[str, Any]]] = None,
) -> Dict[str, Any]:
    if tools and use_ollama_for_tool_rounds():
        return await ollama_http.ollama_chat_round(messages, model=model, tools=tools)
    if _local_engine_name() == "mlx" and not _using_remote_ollama():
        content = await mlx_lm_service.mlx_chat_complete(messages, model=model)
        return {"message": {"role": "assistant", "content": content, "tool_calls": []}}
    return await ollama_http.ollama_chat_round(messages, model=model, tools=tools)
