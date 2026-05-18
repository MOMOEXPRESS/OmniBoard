"""
JSON intent plan produced by the Phase 2 LLM classifier.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

# Tools the intent LLM may emit (subset of Ollama registry).
INTENT_TOOLS = frozenset(
    {
        "launch_app",
        "safari_search",
        "safari_open_url",
        "safari_read_page",
        "reminders_add",
        "reminders_list",
        "notes_create",
        "notes_append",
        "calendar_list_events",
        "calendar_create_event",
        "mail_unread_count",
        "mail_list_recent",
        "mail_compose",
        "messages_open_chat",
        "finder_open_path",
        "finder_list",
        "list_installed_apps",
        "launch_installed_app",
        "web_search",
        "browser_navigate",
        "browser_search",
        "browser_read_page",
        "gmail_open_web",
        "contacts_search",
        "maps_open",
        "maps_directions",
    }
)

TOOL_TO_INTENT = {
    "launch_app": "app_launch",
    "safari_search": "safari_search",
    "safari_open_url": "safari_open_url",
    "safari_read_page": "safari_read_page",
    "reminders_add": "reminder_create",
    "reminders_list": "reminder_list",
    "notes_create": "notes_create",
    "notes_append": "notes_append",
    "calendar_list_events": "calendar_read",
    "calendar_create_event": "calendar_create",
    "mail_unread_count": "mail_unread",
    "mail_list_recent": "mail_list",
    "mail_compose": "mail_compose",
    "messages_open_chat": "messages_open",
    "finder_open_path": "finder_open",
    "finder_list": "finder_list",
    "list_installed_apps": "list_installed",
    "launch_installed_app": "launch_installed",
    "web_search": "web_search",
    "browser_navigate": "browser_navigate",
    "browser_search": "browser_search",
    "browser_read_page": "browser_read_page",
    "gmail_open_web": "gmail_open_web",
    "contacts_search": "contacts_search",
    "maps_open": "maps_open",
    "maps_directions": "maps_directions",
}


@dataclass
class IntentItem:
    tool: str
    slots: Dict[str, Any]
    confidence: float = 0.75


@dataclass
class IntentPlan:
    intents: List[IntentItem] = field(default_factory=list)
    clarification: Optional[str] = None
    raw_json: str = ""

    @property
    def is_empty(self) -> bool:
        return not self.intents and not self.clarification
