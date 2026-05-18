"""
Ollama-compatible tool schemas for the agent loop.
"""

from __future__ import annotations

from typing import Any, List

OLLAMA_TOOL_DEFINITIONS: List[dict[str, Any]] = [
    {
        "type": "function",
        "function": {
            "name": "launch_app",
            "description": (
                "Launch a GUI application on the user's computer. "
                "Only works for apps on the Omniboard allow-list."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "app_id": {
                        "type": "string",
                        "description": "macOS app name for `open -a`, e.g. Safari, Calculator, Notes",
                    },
                },
                "required": ["app_id"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_frontmost_app",
            "description": "Return the name of the frontmost application on macOS (if available).",
            "parameters": {"type": "object", "properties": {}},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "list_allowed_apps",
            "description": "List app names the user has allow-listed for launch_app.",
            "parameters": {"type": "object", "properties": {}},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "calendar_list_events",
            "description": (
                "List calendar events in a date range from the user's macOS Calendar app. "
                "Use range_hint today, tomorrow, or week, or explicit start_iso/end_iso."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "range_hint": {
                        "type": "string",
                        "enum": ["today", "tomorrow", "week"],
                        "description": "Shortcut for common ranges",
                    },
                    "start_iso": {"type": "string", "description": "ISO8601 range start (optional)"},
                    "end_iso": {"type": "string", "description": "ISO8601 range end (optional)"},
                    "limit": {"type": "integer", "description": "Max events (default 25)"},
                },
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "maps_open",
            "description": "Open Apple Maps to search for a place or address.",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "Place name or search query"},
                    "address": {"type": "string", "description": "Street address (alternative to query)"},
                },
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "maps_directions",
            "description": "Open Apple Maps with driving/walking/transit directions.",
            "parameters": {
                "type": "object",
                "properties": {
                    "destination": {"type": "string", "description": "Where to go"},
                    "origin": {"type": "string", "description": "Starting point (optional)"},
                    "mode": {
                        "type": "string",
                        "enum": ["d", "w", "r"],
                        "description": "d=driving, w=walking, r=transit",
                    },
                },
                "required": ["destination"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "contacts_search",
            "description": "Search macOS Contacts by name fragment.",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "Name or partial name"},
                    "limit": {"type": "integer"},
                },
                "required": ["query"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "reminders_list",
            "description": "List reminders from macOS Reminders app.",
            "parameters": {
                "type": "object",
                "properties": {
                    "list_name": {"type": "string", "description": "Filter to a specific list"},
                    "limit": {"type": "integer"},
                    "include_completed": {"type": "boolean"},
                },
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "safari_search",
            "description": (
                "Open Safari to a web search and optionally read top result titles from the page."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "Search query"},
                    "read_results": {
                        "type": "boolean",
                        "description": "If true, read top link titles from the results page",
                    },
                    "limit": {"type": "integer"},
                },
                "required": ["query"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "safari_open_url",
            "description": "Open a URL in Safari and optionally read visible page text.",
            "parameters": {
                "type": "object",
                "properties": {
                    "url": {"type": "string"},
                    "read_page": {"type": "boolean"},
                    "max_chars": {"type": "integer"},
                },
                "required": ["url"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "safari_read_page",
            "description": "Read visible text from Safari's front tab without navigating.",
            "parameters": {
                "type": "object",
                "properties": {
                    "max_chars": {"type": "integer"},
                    "wait_sec": {"type": "number"},
                },
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "safari_click",
            "description": (
                "Click a link or button in Safari's front tab — e.g. open the 2nd search result "
                "or click a link matching visible text."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "result_index": {
                        "type": "integer",
                        "description": "1-based index of a search result link to click",
                    },
                    "link_text": {"type": "string", "description": "Substring of link or button text to click"},
                    "button_text": {"type": "string", "description": "Visible label of a button to press"},
                },
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "web_search",
            "description": (
                "Search the web for a topic. Uses Playwright when available (auto), "
                "otherwise Safari on macOS. Query must be the topic only — not 'search the web for'."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {"type": "string"},
                    "read_results": {"type": "boolean"},
                    "limit": {"type": "integer"},
                },
                "required": ["query"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "browser_search",
            "description": (
                "Headless web search via Playwright (Google/DuckDuckGo). "
                "Returns numbered result titles."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {"type": "string"},
                    "limit": {"type": "integer"},
                },
                "required": ["query"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "browser_read_page",
            "description": "Read visible text from a URL using headless Chromium.",
            "parameters": {
                "type": "object",
                "properties": {
                    "url": {"type": "string"},
                    "max_chars": {"type": "integer"},
                },
                "required": ["url"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "gmail_open_web",
            "description": (
                "Open Gmail in the browser (mail.google.com). Does not send mail. "
                "For local Mail.app inbox use mail_list_recent / mail_unread_count."
            ),
            "parameters": {"type": "object", "properties": {}},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "browser_navigate",
            "description": (
                "Open a URL in headless Chromium (Playwright). "
                "Requires `pip install playwright` and `playwright install chromium` on the API host."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "url": {"type": "string", "description": "https://… or domain name"},
                    "wait_ms": {
                        "type": "integer",
                        "description": "Extra wait after load (ms), max 8000",
                    },
                },
                "required": ["url"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "reminders_add",
            "description": "Add a reminder to macOS Reminders.",
            "parameters": {
                "type": "object",
                "properties": {
                    "title": {"type": "string"},
                    "list_name": {"type": "string"},
                    "body": {"type": "string"},
                    "due_iso": {"type": "string", "description": "ISO8601 due date/time"},
                },
                "required": ["title"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "calendar_create_event",
            "description": (
                "Create an event in macOS Calendar. Stores title and time only — "
                "not the full spoken command. User should confirm in Calendar."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "title": {"type": "string", "description": "Event title (short label)"},
                    "start_iso": {"type": "string", "description": "ISO8601 start time"},
                    "end_iso": {"type": "string", "description": "ISO8601 end time (optional)"},
                    "calendar_name": {"type": "string"},
                    "location": {"type": "string"},
                    "duration_minutes": {"type": "integer"},
                },
                "required": ["title"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "mail_unread_count",
            "description": "Count unread messages in Mail.app inbox.",
            "parameters": {"type": "object", "properties": {}},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "mail_list_recent",
            "description": "List recent inbox messages (subject, sender) from Mail.app.",
            "parameters": {
                "type": "object",
                "properties": {"limit": {"type": "integer"}},
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "mail_compose",
            "description": (
                "Open a draft email in Mail.app. Never sends automatically — "
                "subject and body are user content only."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "to": {"type": "string"},
                    "subject": {"type": "string"},
                    "body": {"type": "string"},
                },
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "messages_open_chat",
            "description": (
                "Open Messages.app chat with a contact name or handle. "
                "Does not send messages — user confirms in the app."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "buddy": {"type": "string", "description": "Contact name or phone/email"},
                },
                "required": ["buddy"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "notes_append",
            "description": "Append text to an existing note (by title match) or create one.",
            "parameters": {
                "type": "object",
                "properties": {
                    "title": {"type": "string"},
                    "body": {"type": "string"},
                },
                "required": ["body"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "finder_open_path",
            "description": (
                "Open a folder in Finder. Path must be under allowed roots "
                "(e.g. Documents, Downloads, Documents/Projects)."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {"type": "string", "description": "Folder path phrase, e.g. Documents or Downloads"},
                },
                "required": ["path"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "finder_list",
            "description": "List files and folders in an allow-listed directory (summary for the user).",
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {"type": "string"},
                    "limit": {"type": "integer"},
                },
                "required": ["path"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "list_installed_apps",
            "description": "List application names found in /Applications and ~/Applications.",
            "parameters": {
                "type": "object",
                "properties": {"limit": {"type": "integer"}},
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "launch_installed_app",
            "description": (
                "Launch an app from /Applications by name (fuzzy match). "
                "Use when the app is not on the Tier A allow-list."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "app_name": {"type": "string", "description": "App name as shown in Finder"},
                },
                "required": ["app_name"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "notes_create",
            "description": (
                "Create a note in macOS Notes. Use title/body for the content only — "
                "never include phrases like 'leave a note' in the text."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "title": {"type": "string", "description": "Note title (short label)"},
                    "body": {"type": "string", "description": "Note body text"},
                },
            },
        },
    },
]

TOOL_NAMES = {t["function"]["name"] for t in OLLAMA_TOOL_DEFINITIONS}
