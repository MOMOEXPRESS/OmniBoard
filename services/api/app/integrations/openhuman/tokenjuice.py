"""
Lightweight text compaction inspired by OpenHuman TokenJuice.

Full rule engine lives in vendor/openhuman/src/openhuman/tokenjuice (Rust).
This module applies safe, generic shrink steps before LLM context injection.
"""

from __future__ import annotations

import re
from html import unescape
from typing import Optional

_TAG_RE = re.compile(r"<[^>]+>")
_WS_RE = re.compile(r"\s+")
_URL_RE = re.compile(r"https?://[^\s<>\"']{40,}")


def html_to_plain(text: str) -> str:
    """Strip HTML tags and collapse whitespace (no external deps)."""
    if not text:
        return ""
    out = unescape(text)
    out = _TAG_RE.sub(" ", out)
    out = _WS_RE.sub(" ", out).strip()
    return out


def shorten_urls(text: str, max_len: int = 48) -> str:
    def _repl(match: re.Match[str]) -> str:
        url = match.group(0)
        if len(url) <= max_len:
            return url
        return url[: max_len - 3] + "..."

    return _URL_RE.sub(_repl, text)


def compact_for_llm(
    text: str,
    *,
    max_chars: Optional[int] = 12_000,
    strip_html: bool = True,
) -> str:
    """Reduce noisy tool/web payloads before they enter the model."""
    if not text:
        return ""
    out = html_to_plain(text) if strip_html and "<" in text else text
    out = shorten_urls(out)
    out = _WS_RE.sub(" ", out).strip()
    if max_chars and len(out) > max_chars:
        out = out[: max_chars - 20] + "\n… [truncated]"
    return out
