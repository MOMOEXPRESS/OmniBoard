"""
MLX-LM inference — in-process Apple Silicon path (faster than Ollama HTTP).

WHY separate module: optional dependency; import fails gracefully on Linux/Intel.
"""

from __future__ import annotations

import asyncio
import logging
import threading
from typing import Any, AsyncIterator, Dict, List, Optional, Tuple

from app.core.config import get_settings

logger = logging.getLogger(__name__)

_load_lock = asyncio.Lock()
_cached: Tuple[Any, Any, str] | None = None


def mlx_available() -> bool:
    try:
        import mlx_lm  # noqa: F401

        return True
    except ImportError:
        return False


async def _get_model_and_tokenizer(model_id: str) -> Tuple[Any, Any]:
    global _cached
    if _cached is not None and _cached[2] == model_id:
        return _cached[0], _cached[1]

    async with _load_lock:
        if _cached is not None and _cached[2] == model_id:
            return _cached[0], _cached[1]

        def _load() -> Tuple[Any, Any]:
            from mlx_lm import load

            logger.info("mlx_lm_loading model=%s", model_id)
            model, tokenizer = load(model_id)
            return model, tokenizer

        loop = asyncio.get_running_loop()
        model, tokenizer = await loop.run_in_executor(None, _load)
        _cached = (model, tokenizer, model_id)
        return model, tokenizer


def _format_messages(messages: List[Dict[str, Any]], tokenizer: Any) -> str:
    if hasattr(tokenizer, "apply_chat_template"):
        try:
            return tokenizer.apply_chat_template(
                messages,
                tokenize=False,
                add_generation_prompt=True,
            )
        except Exception as exc:  # noqa: BLE001
            logger.debug("mlx_chat_template_fallback err=%s", exc)

    parts: list[str] = []
    for m in messages:
        role = m.get("role") or "user"
        content = (m.get("content") or "").strip()
        if not content and m.get("tool_calls"):
            continue
        parts.append(f"{role}: {content}")
    parts.append("assistant:")
    return "\n".join(parts)


def _generate_sync(
    model: Any,
    tokenizer: Any,
    prompt: str,
    *,
    max_tokens: int,
) -> str:
    from mlx_lm import generate

    text = generate(
        model,
        tokenizer,
        prompt=prompt,
        max_tokens=max_tokens,
        verbose=False,
    )
    return (text or "").strip()


def _stream_to_queue(
    model: Any,
    tokenizer: Any,
    prompt: str,
    *,
    max_tokens: int,
    loop: asyncio.AbstractEventLoop,
    queue: asyncio.Queue[str | None],
) -> None:
    try:
        try:
            from mlx_lm import stream_generate
        except ImportError:
            text = _generate_sync(model, tokenizer, prompt, max_tokens=max_tokens)
            if text:
                loop.call_soon_threadsafe(queue.put_nowait, text)
            return

        for resp in stream_generate(
            model,
            tokenizer,
            prompt=prompt,
            max_tokens=max_tokens,
        ):
            piece = getattr(resp, "text", None)
            if piece is None and isinstance(resp, str):
                piece = resp
            if piece:
                loop.call_soon_threadsafe(queue.put_nowait, piece)
    except Exception as exc:  # noqa: BLE001
        logger.exception("mlx_stream_failed")
        loop.call_soon_threadsafe(queue.put_nowait, f"[Error: {exc}]")
    finally:
        loop.call_soon_threadsafe(queue.put_nowait, None)


async def mlx_chat_complete(
    messages: List[Dict[str, Any]],
    *,
    model: Optional[str] = None,
) -> str:
    if not mlx_available():
        raise RuntimeError("mlx_lm is not installed (Apple Silicon + pip install mlx-lm)")

    settings = get_settings()
    model_id = model or settings.omniboard_mlx_model
    max_tokens = settings.omniboard_mlx_max_tokens

    m, t = await _get_model_and_tokenizer(model_id)
    prompt = _format_messages(messages, t)

    loop = asyncio.get_running_loop()
    return await loop.run_in_executor(
        None,
        lambda: _generate_sync(m, t, prompt, max_tokens=max_tokens),
    )


async def mlx_chat_stream(
    messages: List[Dict[str, Any]],
    *,
    model: Optional[str] = None,
) -> AsyncIterator[str]:
    if not mlx_available():
        raise RuntimeError("mlx_lm is not installed (Apple Silicon + pip install mlx-lm)")

    settings = get_settings()
    model_id = model or settings.omniboard_mlx_model
    max_tokens = settings.omniboard_mlx_max_tokens

    m, t = await _get_model_and_tokenizer(model_id)
    prompt = _format_messages(messages, t)

    loop = asyncio.get_running_loop()
    queue: asyncio.Queue[str | None] = asyncio.Queue()

    thread = threading.Thread(
        target=_stream_to_queue,
        args=(m, t, prompt),
        kwargs={"max_tokens": max_tokens, "loop": loop, "queue": queue},
        daemon=True,
    )
    thread.start()

    while True:
        piece = await queue.get()
        if piece is None:
            break
        yield piece

    thread.join(timeout=0.1)
