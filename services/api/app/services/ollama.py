"""
Thin Ollama HTTP client for chat completions.

WHY httpx instead of the Ollama Python SDK: fewer moving parts for beginners,
easy to read, and maps 1:1 to Ollama's documented REST API.
"""

from __future__ import annotations

import asyncio
import json
import logging
from typing import Any, AsyncIterator, Dict, List, Optional

import httpx

from app.core.config import get_settings

logger = logging.getLogger(__name__)


async def _sleep_backoff(attempt: int) -> None:
    settings = get_settings()
    base = max(0.05, float(settings.omniboard_ollama_retry_backoff_sec))
    await asyncio.sleep(base * (2**attempt))


async def ollama_chat_stream(
    messages: List[Dict[str, Any]],
    model: Optional[str] = None,
) -> AsyncIterator[str]:
    """
    Stream assistant tokens from Ollama's `/api/chat` endpoint.

    WHY async iterator: lets FastAPI stream chunks to the client without buffering
    the entire completion in RAM.
    """
    settings = get_settings()
    model_name = model or settings.omniboard_default_model
    url = f"{settings.effective_ollama_host}/api/chat"
    payload: Dict[str, Any] = {
        "model": model_name,
        "messages": messages,
        "stream": True,
    }
    max_retries = max(1, int(settings.omniboard_ollama_max_retries))
    last_exc: Exception | None = None
    for attempt in range(max_retries):
        try:
            async with httpx.AsyncClient(timeout=httpx.Timeout(90.0, connect=10.0)) as client:
                async with client.stream("POST", url, json=payload) as resp:
                    resp.raise_for_status()
                    async for line in resp.aiter_lines():
                        if not line:
                            continue
                        try:
                            data = json.loads(line)
                        except json.JSONDecodeError:
                            continue
                        msg = data.get("message") or {}
                        piece = msg.get("content")
                        if piece:
                            yield piece
            return
        except (httpx.HTTPError, httpx.TransportError) as exc:
            last_exc = exc
            logger.warning("ollama_stream_retry attempt=%s/%s err=%s", attempt + 1, max_retries, exc)
            if attempt >= max_retries - 1:
                break
            await _sleep_backoff(attempt)
    if last_exc:
        raise last_exc


async def ollama_chat_round(
    messages: List[Dict[str, Any]],
    model: Optional[str] = None,
    tools: Optional[List[Dict[str, Any]]] = None,
) -> Dict[str, Any]:
    """
    One non-streaming `/api/chat` round; may return `message.tool_calls`.
    """
    settings = get_settings()
    model_name = model or settings.omniboard_default_model
    url = f"{settings.effective_ollama_host}/api/chat"
    payload: Dict[str, Any] = {
        "model": model_name,
        "messages": messages,
        "stream": False,
    }
    if tools:
        payload["tools"] = tools
    max_retries = max(1, int(settings.omniboard_ollama_max_retries))
    last_exc: Exception | None = None
    for attempt in range(max_retries):
        try:
            async with httpx.AsyncClient(timeout=httpx.Timeout(45.0, connect=10.0)) as client:
                r = await client.post(url, json=payload)
                r.raise_for_status()
                return r.json()
        except (httpx.HTTPError, httpx.TransportError) as exc:
            last_exc = exc
            logger.warning("ollama_round_retry attempt=%s/%s err=%s", attempt + 1, max_retries, exc)
            if attempt >= max_retries - 1:
                break
            await _sleep_backoff(attempt)
    if last_exc:
        raise last_exc
    return {}


async def ollama_chat_complete(
    messages: List[Dict[str, str]],
    model: Optional[str] = None,
) -> str:
    """Non-streaming helper — collects full assistant text (handy for tests)."""
    settings = get_settings()
    model_name = model or settings.omniboard_default_model
    url = f"{settings.effective_ollama_host}/api/chat"
    payload = {"model": model_name, "messages": messages, "stream": False}
    max_retries = max(1, int(settings.omniboard_ollama_max_retries))
    last_exc: Exception | None = None
    for attempt in range(max_retries):
        try:
            async with httpx.AsyncClient(timeout=120) as client:
                r = await client.post(url, json=payload)
                r.raise_for_status()
                data = r.json()
                return (data.get("message") or {}).get("content") or ""
        except (httpx.HTTPError, httpx.TransportError) as exc:
            last_exc = exc
            logger.warning("ollama_complete_retry attempt=%s/%s err=%s", attempt + 1, max_retries, exc)
            if attempt >= max_retries - 1:
                break
            await _sleep_backoff(attempt)
    if last_exc:
        raise last_exc
