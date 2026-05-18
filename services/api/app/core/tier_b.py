"""
Tier B — macOS write / compose tools (AppleScript, confirm-before-send patterns).

Tier A covers launch + read (Safari search, calendar list, contacts search).
Tier B adds drafts and creates without auto-send for Mail/Messages.
"""

from __future__ import annotations

TIER_B_SHIPPED_TOOLS: tuple[str, ...] = (
    "notes_append",
    "calendar_create_event",
    "mail_unread_count",
    "mail_list_recent",
    "mail_compose",
    "messages_open_chat",
)
