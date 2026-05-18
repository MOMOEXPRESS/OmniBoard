"""
Optional Playwright automation — headless Chromium for multi-step web tasks.

Install on the API host when needed:
  pip install playwright && playwright install chromium
"""

from __future__ import annotations

import json
import logging
import re
import urllib.parse
from typing import Any, List

logger = logging.getLogger(__name__)


def _normalize_url(url: str) -> str:
    raw = (url or "").strip()
    if not raw:
        raise ValueError("url is required")
    if not raw.startswith(("http://", "https://")):
        raw = f"https://{raw}"
    parsed = urlparse(raw)
    if not parsed.netloc:
        raise ValueError("invalid url")
    return raw


def browser_navigate(url: str, *, wait_ms: int = 1500) -> dict[str, Any]:
    """Open a URL in headless Chromium and return the page title."""
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        return {
            "ok": False,
            "error": "Playwright not installed. Run: pip install playwright && playwright install chromium",
        }

    target = _normalize_url(url)
    wait_ms = max(0, min(int(wait_ms), 8000))
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            try:
                page = browser.new_page()
                page.goto(target, wait_until="domcontentloaded", timeout=30_000)
                if wait_ms:
                    page.wait_for_timeout(wait_ms)
                title = (page.title() or "").strip()
                return {
                    "ok": True,
                    "summary": f"Opened {target}" + (f" — {title}" if title else ""),
                    "title": title,
                    "url": page.url,
                }
            finally:
                browser.close()
    except Exception as exc:  # noqa: BLE001 — surfaced to the agent as tool JSON
        return {"ok": False, "error": str(exc)}


def browser_navigate_json(url: str, *, wait_ms: int = 1500) -> str:
    return json.dumps(browser_navigate(url, wait_ms=wait_ms))


def playwright_available() -> bool:
    try:
        import playwright  # noqa: F401

        return True
    except ImportError:
        return False


def _search_url(query: str, *, engine: str = "google") -> str:
    enc = urllib.parse.quote((query or "").strip())
    if (engine or "").strip().lower() == "duckduckgo":
        return f"https://duckduckgo.com/?q={enc}"
    return f"https://www.google.com/search?q={enc}"


def browser_search(query: str, *, limit: int = 6, wait_ms: int = 2000, engine: str = "google") -> dict[str, Any]:
    """Headless search — extract top result titles from SERP."""
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        return {
            "ok": False,
            "error": "Playwright not installed. Run: pip install playwright && playwright install chromium",
        }

    q = (query or "").strip()
    if not q:
        return {"ok": False, "error": "query is required"}

    target = _search_url(q, engine=engine)
    lim = max(1, min(int(limit), 12))
    wait_ms = max(0, min(int(wait_ms), 8000))

    js = f"""
() => {{
  const out = [];
  const seen = new Set();
  const push = (title, url) => {{
    const t = (title || "").trim();
    const u = (url || "").trim();
    if (!t || !u || seen.has(u)) return;
    seen.add(u);
    out.push({{ title: t, url: u }});
  }};
  document.querySelectorAll("a h3").forEach((h) => {{
    const a = h.closest("a");
    if (a) push(h.innerText, a.href);
  }});
  document.querySelectorAll(".result__a").forEach((a) => {{
    push(a.innerText, a.href);
  }});
  return out.slice(0, {lim});
}}
"""

    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            try:
                page = browser.new_page()
                page.goto(target, wait_until="domcontentloaded", timeout=30_000)
                if wait_ms:
                    page.wait_for_timeout(wait_ms)
                raw = page.evaluate(js)
                results: List[dict[str, str]] = []
                for item in raw or []:
                    if isinstance(item, dict):
                        results.append(
                            {"title": str(item.get("title") or ""), "url": str(item.get("url") or "")}
                        )
                lines = [f"**Web search** for {q!r}:"]
                for i, row in enumerate(results, start=1):
                    lines.append(f"{i}. {row['title']}")
                summary = "\n".join(lines) if results else f"Searched the web for {q!r} (no titles parsed — page layout may have changed)."
                return {
                    "ok": True,
                    "query": q,
                    "engine": engine,
                    "results": results,
                    "count": len(results),
                    "summary": summary,
                }
            finally:
                browser.close()
    except Exception as exc:  # noqa: BLE001
        logger.debug("browser_search_failed", exc_info=exc)
        return {"ok": False, "error": str(exc)}


def browser_read_page(url: str, *, max_chars: int = 6000, wait_ms: int = 2000) -> dict[str, Any]:
    """Fetch visible page text via headless Chromium."""
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        return {
            "ok": False,
            "error": "Playwright not installed. Run: pip install playwright && playwright install chromium",
        }

    target = _normalize_url(url)
    max_chars = max(500, min(int(max_chars), 20_000))
    wait_ms = max(0, min(int(wait_ms), 8000))

    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            try:
                page = browser.new_page()
                page.goto(target, wait_until="domcontentloaded", timeout=30_000)
                if wait_ms:
                    page.wait_for_timeout(wait_ms)
                title = (page.title() or "").strip()
                text = page.evaluate(
                    "() => (document.body && document.body.innerText) ? document.body.innerText : ''"
                )
                body = re.sub(r"\n{3,}", "\n\n", (text or "").strip())
                if len(body) > max_chars:
                    body = body[:max_chars] + "…"
                summary = f"**{title or target}**\n\n{body[:1200]}" if body else f"Opened {target} (no text extracted)."
                return {
                    "ok": True,
                    "url": page.url,
                    "title": title,
                    "text": body,
                    "chars": len(body),
                    "summary": summary,
                }
            finally:
                browser.close()
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": str(exc)}


def browser_search_json(query: str, **kwargs: Any) -> str:
    return json.dumps(browser_search(query, **kwargs))


def browser_read_page_json(url: str, **kwargs: Any) -> str:
    return json.dumps(browser_read_page(url, **kwargs))
