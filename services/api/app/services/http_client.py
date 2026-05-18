"""Shared async HTTP client for outbound glance / weather / market fetches."""

from __future__ import annotations

import httpx

_HTTP_HEADERS = {"User-Agent": "Mozilla/5.0 (Macintosh; Omniboard/1.0)"}

_client: httpx.AsyncClient | None = None


def get_http_client() -> httpx.AsyncClient:
    global _client
    if _client is None or _client.is_closed:
        _client = httpx.AsyncClient(
            timeout=httpx.Timeout(10.0, connect=5.0),
            follow_redirects=True,
            headers=_HTTP_HEADERS,
        )
    return _client


async def close_http_client() -> None:
    global _client
    if _client is not None and not _client.is_closed:
        await _client.aclose()
    _client = None
