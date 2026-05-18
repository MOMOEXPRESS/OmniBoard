"""
Tier A — default macOS apps and shipped agent tools (local, no cloud).

Used for allow-list defaults, diagnostics, and voice alias resolution.
"""

from __future__ import annotations

# Exact names for macOS `open -a` (must match installed app names).
TIER_A_MACOS_APPS: tuple[str, ...] = (
    "Safari",
    "Calculator",
    "Notes",
    "Reminders",
    "Maps",
    "Mail",
    "Messages",
    "Calendar",
    "Contacts",
    "FaceTime",
    "Photos",
    "Music",
    "Freeform",
    "Finder",
    "Terminal",
)

# Voice / ASR variants → canonical allow-list name (lowercase keys).
APP_VOICE_ALIASES: dict[str, str] = {
    "safari": "Safari",
    "calculator": "Calculator",
    "calc": "Calculator",
    "notes": "Notes",
    "note": "Notes",
    "notes app": "Notes",
    "reminders": "Reminders",
    "reminder": "Reminders",
    "reminders app": "Reminders",
    "maps": "Maps",
    "apple maps": "Maps",
    "maps app": "Maps",
    "mail": "Mail",
    "email": "Mail",
    "mail app": "Mail",
    "messages": "Messages",
    "message": "Messages",
    "messages app": "Messages",
    "imessage": "Messages",
    "texts": "Messages",
    "calendar": "Calendar",
    "calendar app": "Calendar",
    "ical": "Calendar",
    "contacts": "Contacts",
    "contact": "Contacts",
    "contacts app": "Contacts",
    "address book": "Contacts",
    "facetime": "FaceTime",
    "face time": "FaceTime",
    "photos": "Photos",
    "photo": "Photos",
    "photos app": "Photos",
    "music": "Music",
    "apple music": "Music",
    "music app": "Music",
    "freeform": "Freeform",
    "free form": "Freeform",
    "finder": "Finder",
    "terminal": "Terminal",
    "terminal app": "Terminal",
}

# Tools wired in comprehension + executor (Tier A scope).
TIER_A_SHIPPED_TOOLS: tuple[str, ...] = (
    "launch_app",
    "get_frontmost_app",
    "list_allowed_apps",
    "safari_search",
    "safari_open_url",
    "safari_read_page",
    "safari_click",
    "reminders_add",
    "reminders_list",
    "notes_create",
    "calendar_list_events",
    "contacts_search",
    "maps_open",
    "maps_directions",
)


def tier_a_apps_csv() -> str:
    return ",".join(TIER_A_MACOS_APPS)


def normalize_app_voice_name(raw: str) -> str:
    """Map spoken aliases to canonical app name before fuzzy match."""
    key = (raw or "").strip().lower()
    if not key:
        return ""
    if key in APP_VOICE_ALIASES:
        return APP_VOICE_ALIASES[key]
    return raw.strip()
