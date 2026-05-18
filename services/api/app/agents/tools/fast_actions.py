"""
Instant local actions — no Ollama, no Chroma. Used for open/launch commands.
"""

from __future__ import annotations

import json
import re
from typing import Optional

from app.agents.reasoning.fuzzy_apps import extract_app_phrase, resolve_app_name
from app.agents.reasoning.slot_sanitizer import clean_search_query
from app.agents.tools.executor import ToolExecutionError, execute_tool
from app.services.macos.calendar import try_calendar_query_reply

_OPEN_APP_RE = re.compile(
    r"^\s*(?:please\s+)?(?:open|launch|start)\s+(?:the\s+)?(?P<app>[A-Za-z][A-Za-z0-9\s]{0,40})(?:\s+app)?\s*[!?.]*\s*$",
    re.I,
)

_SEARCH_RE = re.compile(
    r"^\s*(?:please\s+)?(?:search(?:\s+up)?(?:\s+for)?|google|look\s+up)\s+(?P<query>.+?)(?:\s+(?:in|on)\s+safari)?\s*[!?.]*\s*$",
    re.I,
)


def extract_raw_user_text(content: str) -> str:
    raw = (content or "").strip()
    if "\n\n---\n\n" in raw and raw.startswith("["):
        return raw.split("\n\n---\n\n", 1)[-1].strip()
    return raw


def try_fast_launch_reply(user_text: str) -> Optional[str]:
    """
    If user asked to open an app, run launch_app immediately and return the reply.
    Returns None when this path does not apply.
    """
    text = extract_raw_user_text(user_text)
    m = _OPEN_APP_RE.match(text)
    if m:
        app = m.group("app").strip()
    else:
        app = extract_app_phrase(text) or ""
    if not app:
        return None
    canonical, _ = resolve_app_name(app)
    if canonical:
        app = canonical
    try:
        result = execute_tool("launch_app", {"app_id": app})
    except ToolExecutionError as exc:
        return f"Couldn't open {app}: {exc}"
    try:
        payload = json.loads(result)
    except json.JSONDecodeError:
        return f"Couldn't open {app} — invalid tool response."
    if payload.get("ok"):
        return f"Opened {app}."
    err = payload.get("error") or "not on your allow-list or not installed"
    return f"Couldn't open {app}: {err}"


def try_fast_search_reply(user_text: str) -> Optional[str]:
    """Instant Safari search without Ollama."""
    text = extract_raw_user_text(user_text)
    m = _SEARCH_RE.match(text)
    if not m:
        return None
    query = clean_search_query(m.group("query").strip())
    if len(query) < 2:
        return None
    try:
        result = execute_tool("safari_search", {"query": query, "read_results": False})
    except ToolExecutionError as exc:
        return f"Couldn't search: {exc}"
    try:
        payload = json.loads(result)
    except json.JSONDecodeError:
        return "Couldn't search — invalid tool response."
    if payload.get("ok"):
        if payload.get("partial") is True or payload.get("failed_count", 0):
            why = payload.get("error") or payload.get("detail") or "some steps failed"
            return f"Partially completed Safari search: {why}."
        summary = payload.get("summary")
        return str(summary) if summary else f"Searched Safari for {query!r}."
    err = payload.get("error") or payload.get("detail") or "failed without details"
    return f"Couldn't search in Safari: {err}"


def try_fast_macos_reply(user_text: str) -> Optional[str]:
    """
    Instant macOS reads/actions without Ollama (launch, calendar, etc.).
    Returns None when no fast path applies.
    """
    launch = try_fast_launch_reply(user_text)
    if launch is not None:
        return launch
    search = try_fast_search_reply(user_text)
    if search is not None:
        return search
    return try_calendar_query_reply(user_text)
