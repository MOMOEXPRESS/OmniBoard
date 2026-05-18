"""
Markdown chunking aligned with OpenHuman Memory Tree conventions (≤3k tokens ≈ chars).

Upstream reference: vendor/openhuman/src/openhuman/memory/tree/
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import List, Optional


# Rough token proxy: ~4 chars per token for English prose.
DEFAULT_MAX_CHARS = 12_000


@dataclass
class MemoryChunk:
    index: int
    text: str
    source: Optional[str] = None


def chunk_markdown(
    body: str,
    *,
    max_chars: int = DEFAULT_MAX_CHARS,
    source: Optional[str] = None,
) -> List[MemoryChunk]:
    """Split markdown into deterministic chunks on paragraph boundaries."""
    body = (body or "").strip()
    if not body:
        return []

    paragraphs = [p.strip() for p in body.split("\n\n") if p.strip()]
    chunks: List[MemoryChunk] = []
    buf: List[str] = []
    buf_len = 0
    idx = 0

    def flush() -> None:
        nonlocal idx, buf, buf_len
        if not buf:
            return
        chunks.append(MemoryChunk(index=idx, text="\n\n".join(buf), source=source))
        idx += 1
        buf = []
        buf_len = 0

    for para in paragraphs:
        add_len = len(para) + (2 if buf else 0)
        if buf and buf_len + add_len > max_chars:
            flush()
        if len(para) > max_chars:
            flush()
            for start in range(0, len(para), max_chars):
                piece = para[start : start + max_chars]
                chunks.append(MemoryChunk(index=idx, text=piece, source=source))
                idx += 1
            continue
        buf.append(para)
        buf_len += add_len

    flush()
    return chunks
