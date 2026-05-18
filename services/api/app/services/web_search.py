"""
Route web search to Safari (Tier A) or Playwright (Tier D) based on settings.
"""

from __future__ import annotations

import json
import sys
from typing import Any

from app.agents.tools import playwright_browser
from app.core.config import get_settings
from app.services.macos import safari as safari_svc


def pick_search_backend() -> str:
    """Return ``safari`` or ``browser``."""
    mode = (get_settings().omniboard_web_search_engine or "auto").strip().lower()
    if mode == "safari":
        return "safari"
    if mode == "browser":
        return "browser"
    if playwright_browser.playwright_available():
        return "browser"
    if sys.platform == "darwin":
        return "safari"
    return "browser"


def run_web_search(
    query: str,
    *,
    read_results: bool = True,
    limit: int = 6,
) -> dict[str, Any]:
    q = (query or "").strip()
    if not q:
        return {"ok": False, "error": "query is required"}

    backend = pick_search_backend()
    engine = (get_settings().omniboard_safari_search_engine or "google").strip().lower()

    if backend == "browser":
        payload = playwright_browser.browser_search(q, limit=limit, engine=engine)
        if payload.get("ok"):
            payload["backend"] = "browser"
            return payload
        if sys.platform == "darwin":
            payload["fallback"] = "safari"
        else:
            return payload

    if sys.platform != "darwin":
        return playwright_browser.browser_search(q, limit=limit, engine=engine)

    try:
        if read_results:
            payload = safari_svc.search_and_summarize(q, limit=limit)
        else:
            detail = safari_svc.open_search(q)
            payload = {"ok": True, "detail": detail, "summary": detail, "results": [], "count": 0}
        payload["backend"] = "safari"
        return payload
    except Exception as exc:  # noqa: BLE001
        if playwright_browser.playwright_available():
            fb = playwright_browser.browser_search(q, limit=limit, engine=engine)
            fb["backend"] = "browser"
            fb["fallback_from"] = "safari"
            return fb
        return {"ok": False, "error": str(exc)}


def run_web_search_json(query: str, **kwargs: Any) -> str:
    return json.dumps(run_web_search(query, **kwargs))
