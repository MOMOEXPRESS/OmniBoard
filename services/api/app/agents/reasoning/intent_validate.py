"""
Validate LLM intent JSON — reject command grammar in slots, normalize keys.
"""

from __future__ import annotations

import re
from typing import Any, Dict, List

from app.agents.reasoning.intent_schema import INTENT_TOOLS, IntentItem, IntentPlan
from app.agents.reasoning.slot_sanitizer import clean_note_body, clean_reminder_title, clean_search_query

_META_IN_SLOT = re.compile(
    r"\b(?:add\s+(?:a\s+)?reminder|remind\s+me|leave\s+(?:a\s+)?note|look\s+up|search\s+for|"
    r"open\s+safari|launch\s+safari|on\s+safari|in\s+safari)\b",
    re.I,
)

_SLOT_ALIASES: Dict[str, Dict[str, str]] = {
    "safari_search": {"search_query": "query", "q": "query", "search": "query", "topic": "query"},
    "web_search": {"search_query": "query", "q": "query", "search": "query", "topic": "query"},
    "browser_search": {"search_query": "query", "q": "query"},
    "launch_app": {"app": "app_id", "application": "app_id", "name": "app_id"},
    "reminders_add": {"reminder": "title", "task": "title", "name": "title"},
    "notes_create": {"content": "body", "text": "body", "note": "body"},
    "notes_append": {"content": "body", "text": "body"},
    "calendar_create_event": {"event": "title", "name": "title", "summary": "title"},
    "mail_compose": {"recipient": "to", "email_to": "to"},
    "messages_open_chat": {"contact": "buddy", "who": "buddy", "name": "buddy"},
    "finder_open_path": {"folder": "path", "directory": "path"},
    "finder_list": {"folder": "path", "directory": "path"},
    "launch_installed_app": {"app": "app_name", "application": "app_name"},
    "maps_open": {"place": "query", "location": "query"},
    "maps_directions": {"to": "destination", "dest": "destination"},
    "contacts_search": {"name": "query", "contact": "query"},
    "safari_open_url": {"link": "url", "address": "url"},
}


def _normalize_slots(tool: str, slots: Dict[str, Any]) -> Dict[str, Any]:
    out: Dict[str, Any] = {}
    aliases = _SLOT_ALIASES.get(tool, {})
    for key, val in slots.items():
        if val is None:
            continue
        k = aliases.get(str(key).lower(), str(key))
        out[k] = val
    return out


def _slot_looks_like_command(tool: str, slots: Dict[str, Any]) -> bool:
    """True if slots still contain instruction phrasing instead of user content."""
    check_keys: List[str] = []
    if tool in ("safari_search", "web_search", "browser_search"):
        check_keys = ["query"]
    elif tool == "reminders_add":
        check_keys = ["title"]
    elif tool == "notes_create":
        check_keys = ["title", "body"]
    elif tool == "launch_app":
        check_keys = ["app_id"]
    elif tool in ("maps_open", "contacts_search"):
        check_keys = ["query"]
    elif tool == "maps_directions":
        check_keys = ["destination"]
    elif tool == "safari_open_url":
        check_keys = ["url"]

    for key in check_keys:
        val = str(slots.get(key) or "").strip()
        if not val:
            continue
        if tool in ("safari_search", "web_search", "browser_search") and key == "query":
            cleaned = clean_search_query(val)
            if not cleaned or len(cleaned) < 2:
                return True
            slots["query"] = cleaned
            val = cleaned
        if tool == "reminders_add" and key == "title":
            cleaned = clean_reminder_title(val)
            if not cleaned:
                return True
            slots["title"] = cleaned
            val = cleaned
        if tool == "notes_create" and key in ("title", "body"):
            cleaned = clean_note_body(val)
            if cleaned:
                slots[key] = cleaned
                val = cleaned
        if _META_IN_SLOT.search(val):
            return True
    return False


def validate_intent_plan(plan: IntentPlan) -> IntentPlan:
    """Drop invalid intents; sanitize slot strings."""
    kept: List[IntentItem] = []
    for item in plan.intents:
        tool = (item.tool or "").strip()
        if tool not in INTENT_TOOLS:
            continue
        slots = _normalize_slots(tool, dict(item.slots or {}))
        if _slot_looks_like_command(tool, slots):
            continue
        conf = float(item.confidence)
        if conf < 0.0 or conf > 1.0:
            conf = 0.75
        kept.append(IntentItem(tool=tool, slots=slots, confidence=conf))
    return IntentPlan(
        intents=kept,
        clarification=plan.clarification,
        raw_json=plan.raw_json,
    )
