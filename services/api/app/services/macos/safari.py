"""
Safari.app — open URLs, search (Google/DuckDuckGo), read SERP titles and page text.
"""

from __future__ import annotations

import json
import logging
import subprocess
import time
import urllib.parse
from dataclasses import dataclass
from typing import List, Optional

from app.core.config import get_settings
from app.services.macos.scripting import MacScriptError, require_macos, run_applescript

logger = logging.getLogger(__name__)


@dataclass
class SearchResultItem:
    title: str
    url: str

    def to_dict(self) -> dict:
        return {"title": self.title, "url": self.url}


def _escape_js(s: str) -> str:
    return s.replace("\\", "\\\\").replace('"', '\\"').replace("\n", " ")


def _search_engine() -> str:
    return (get_settings().omniboard_safari_search_engine or "google").strip().lower()


def build_search_url(query: str) -> str:
    q = (query or "").strip()
    if not q:
        raise MacScriptError("search requires query")
    enc = urllib.parse.quote(q)
    if _search_engine() == "duckduckgo":
        return f"https://duckduckgo.com/?q={enc}"
    return f"https://www.google.com/search?q={enc}"


def open_url(url: str) -> str:
    """Open an arbitrary http(s) URL in Safari."""
    require_macos()
    u = (url or "").strip()
    if not u:
        raise MacScriptError("safari_open_url requires url")
    if not u.startswith(("http://", "https://")):
        u = "https://" + u
    subprocess.run(["open", "-a", "Safari", u], check=True, timeout=10.0)
    return f"Opened Safari to {u}"


def open_search(query: str) -> str:
    """Open Safari to a web search for `query`."""
    require_macos()
    url = build_search_url(query)
    subprocess.run(["open", "-a", "Safari", url], check=True, timeout=10.0)
    return f"Opened Safari with search results for {query!r}."


def _serp_wait_sec() -> float:
    return min(max(float(get_settings().omniboard_safari_serp_wait_sec), 0.5), 8.0)


def _run_tab_javascript(js: str, *, timeout_sec: float = 12.0) -> str:
    js_lit = _escape_js(js)
    script = f'''
set out to ""
tell application "Safari"
    if (count of windows) = 0 then return ""
    tell front window
        if (count of tabs) = 0 then return ""
        set t to current tab
        try
            set out to do JavaScript "{js_lit}" in t
        end try
    end tell
end tell
return out
'''
    return run_applescript(script, timeout_sec=timeout_sec)


def read_front_tab_search_results(
    *,
    limit: int = 6,
    wait_sec: Optional[float] = None,
    retry_once: bool = True,
) -> List[SearchResultItem]:
    """
    Best-effort: read link titles from the front Safari tab (Google / DuckDuckGo SERPs).
    """
    require_macos()
    lim = max(1, min(int(limit), 10))
    delay = _serp_wait_sec() if wait_sec is None else min(max(float(wait_sec), 0.5), 8.0)
    time.sleep(delay)

    engine = _search_engine()
    if engine == "duckduckgo":
        selector = (
            'Array.from(document.querySelectorAll("article h2 a, a.result__a, [data-testid=result-title-a]"))'
        )
    else:
        selector = (
            'Array.from(document.querySelectorAll("a h3, div.g a h3, #search a h3, div[data-sokoban-container] a h3"))'
        )

    js = (
        f"{selector}"
        f".slice(0,{lim}).map(a => {{"
        'const href = a.href || "";'
        'let title = (a.innerText || a.textContent || "").trim();'
        'const h3 = a.querySelector("h3");'
        'if (h3) title = (h3.innerText || "").trim();'
        'return href + "|||" + title;'
        "}}).filter(x => x.includes('|||') && x.split('|||')[1].length > 1).join('\\n')"
    )

    def _parse(raw: str) -> List[SearchResultItem]:
        items: List[SearchResultItem] = []
        for line in (raw or "").splitlines():
            if "|||" not in line:
                continue
            url, title = line.split("|||", 1)
            url, title = url.strip(), title.strip()
            if title and url.startswith("http"):
                items.append(SearchResultItem(title=title, url=url))
        return items[:lim]

    try:
        raw = _run_tab_javascript(js)
        items = _parse(raw)
        if items or not retry_once:
            return items
        time.sleep(min(delay * 0.6, 2.0))
        raw = _run_tab_javascript(js)
        return _parse(raw)
    except MacScriptError:
        logger.exception("safari_read_results_failed")
        return []


def read_front_tab_page_text(*, max_chars: int = 4000, wait_sec: float = 1.0) -> str:
    """Extract visible text from the front Safari tab (article/main/body)."""
    require_macos()
    time.sleep(min(max(wait_sec, 0.0), 5.0))
    cap = max(500, min(int(max_chars), 12_000))
    js = (
        "(function(){"
        'const root = document.querySelector("article") || document.querySelector("main") '
        '|| document.querySelector("[role=main]") || document.body;'
        'if(!root) return "";'
        f'const t = (root.innerText || "").replace(/\\s+/g," ").trim();'
        f"return t.length > {cap} ? t.slice(0,{cap}) + '…' : t;"
        "})()"
    )
    try:
        return (_run_tab_javascript(js) or "").strip()
    except MacScriptError:
        logger.exception("safari_read_page_failed")
        return ""


def format_search_reply(query: str, items: List[SearchResultItem], *, opened: bool) -> str:
    lines: List[str] = []
    if opened:
        lines.append(f"Opened Safari — search: **{query}**")
    if not items:
        lines.append("Results are in Safari (couldn't read titles from the page yet).")
        return "\n".join(lines)
    lines.append(f"Top results ({len(items)}):")
    for i, it in enumerate(items, start=1):
        lines.append(f"{i}. {it.title}")
    return "\n".join(lines)


def format_page_reply(url: str, text: str, *, opened: bool) -> str:
    lines: List[str] = []
    if opened:
        lines.append(f"Opened Safari — {url}")
    snippet = (text or "").strip()
    if not snippet:
        lines.append("Page is open (couldn't read visible text yet).")
        return "\n".join(lines)
    if len(snippet) > 800:
        snippet = snippet[:800].rsplit(" ", 1)[0] + "…"
    lines.append("Page summary:")
    lines.append(snippet)
    return "\n".join(lines)


def search_and_summarize(query: str, *, limit: int = 6) -> dict:
    detail = open_search(query)
    items = read_front_tab_search_results(limit=limit)
    summary = format_search_reply(query, items, opened=True)
    return {
        "ok": True,
        "detail": detail,
        "query": query,
        "results": [i.to_dict() for i in items],
        "summary": summary,
        "count": len(items),
    }


def click_front_tab_link(
    *,
    result_index: Optional[int] = None,
    link_text: Optional[str] = None,
    button_text: Optional[str] = None,
) -> dict:
    """
    Click a link or button in Safari's front tab (SERP result, anchor text, or button label).
    """
    require_macos()
    target = (link_text or button_text or "").strip()
    idx = result_index

    if idx is not None:
        i = max(1, min(int(idx), 10)) - 1
        engine = _search_engine()
        if engine == "duckduckgo":
            sel = 'document.querySelectorAll("article h2 a, a.result__a")'
        else:
            sel = 'document.querySelectorAll("a h3, div.g a h3, #search a h3")'
        js = (
            "(function(){"
            f"const nodes = Array.from({sel});"
            f"const el = nodes[{i}] ? (nodes[{i}].closest('a') || nodes[{i}]) : null;"
            "if(!el) return 'NOT_FOUND';"
            "el.click();"
            "return (el.href || el.innerText || 'clicked').slice(0,200);"
            "})()"
        )
    elif target:
        esc = json.dumps(target)
        js = (
            "(function(){"
            f"const q = {esc}.toLowerCase();"
            "const candidates = Array.from(document.querySelectorAll('a, button, [role=button], input[type=submit]'));"
            "const el = candidates.find(n => {"
            "const t = (n.innerText || n.textContent || n.value || n.getAttribute('aria-label') || '').trim().toLowerCase();"
            "return t && (t.includes(q) || q.includes(t));"
            "});"
            "if(!el) return 'NOT_FOUND';"
            "el.click();"
            "return (el.href || el.innerText || el.value || 'clicked').slice(0,200);"
            "})()"
        )
    else:
        raise MacScriptError("click requires result_index or link_text")

    try:
        raw = (_run_tab_javascript(js) or "").strip()
        ok = raw and raw != "NOT_FOUND"
        label = target or f"result #{result_index}"
        summary = f"Clicked {label!r} in Safari." if ok else f"Couldn't find {label!r} to click in Safari."
        return {
            "ok": ok,
            "detail": raw,
            "summary": summary,
            "clicked": raw if ok else None,
        }
    except MacScriptError as exc:
        return {"ok": False, "error": str(exc), "summary": f"Couldn't click in Safari: {exc}"}


def open_url_and_read(url: str, *, max_chars: int = 4000) -> dict:
    detail = open_url(url)
    time.sleep(min(_serp_wait_sec() * 0.5, 2.0))
    text = read_front_tab_page_text(max_chars=max_chars)
    summary = format_page_reply(url, text, opened=True)
    return {
        "ok": True,
        "detail": detail,
        "url": url,
        "text": text,
        "summary": summary,
        "chars": len(text),
    }
