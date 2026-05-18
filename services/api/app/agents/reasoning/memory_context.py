"""
Memory injection modeled on OpenHuman's DefaultMemoryLoader.

Per-turn context rides on the user message (not rebuilding the system prompt).
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import List, Optional

from app.core.config import get_settings
from app.integrations.openhuman.tokenjuice import compact_for_llm
from app.services import memory_service

logger = logging.getLogger(__name__)

DEFAULT_LIMIT = 5
DEFAULT_MIN_SCORE = 0.0  # Chroma distance scores vary; filter loosely
DEFAULT_MAX_CHARS = 2000
SNIPPET_MAX = 280


@dataclass
class MemoryHit:
    document: str
    score: Optional[float] = None
    kind: Optional[str] = None


def recall_hits(query: str, *, limit: int = DEFAULT_LIMIT) -> List[MemoryHit]:
    try:
        raw = memory_service.query_memory(query=query, n_results=limit)
    except Exception:  # noqa: BLE001
        logger.exception("memory_recall_failed")
        return []
    hits: List[MemoryHit] = []
    for row in raw:
        doc = (row.get("document") or "").strip()
        if not doc:
            continue
        meta = row.get("metadata") or {}
        dist = row.get("distance")
        score = (1.0 - float(dist)) if dist is not None else None
        if score is not None and score < DEFAULT_MIN_SCORE:
            continue
        if len(doc) > SNIPPET_MAX:
            doc = doc[: SNIPPET_MAX - 1] + "…"
        hits.append(
            MemoryHit(
                document=doc,
                score=score,
                kind=meta.get("kind") if isinstance(meta, dict) else None,
            )
        )
    return hits


def format_memory_block(hits: List[MemoryHit]) -> str:
    if not hits:
        return ""
    lines = ["[Retrieved memory — use only if relevant; cite with [^n] if used]"]
    for i, h in enumerate(hits, start=1):
        kind = f" ({h.kind})" if h.kind else ""
        lines.append(f"[{i}]{kind} {h.document}")
    return "\n".join(lines)


def load_context_for_user_message(user_message: str) -> str:
    """OpenHuman-style per-turn memory block for the user message prefix."""
    hits = recall_hits(user_message)
    block = format_memory_block(hits)
    if not block:
        return ""
    settings = get_settings()
    if settings.omniboard_openhuman_compact_context:
        block = compact_for_llm(block, max_chars=DEFAULT_MAX_CHARS)
    return block


def inject_into_last_user(messages: List[dict[str, str]], user_message: str) -> List[dict[str, str]]:
    """Prefix the last user turn with memory context without touching system prompt."""
    block = load_context_for_user_message(user_message)
    if not block:
        return messages
    out = [dict(m) for m in messages]
    for i in range(len(out) - 1, -1, -1):
        if out[i].get("role") == "user":
            out[i] = {
                "role": "user",
                "content": f"{block}\n\n---\n\n{out[i]['content']}",
            }
            break
    return out
