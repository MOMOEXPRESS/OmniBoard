"""
Messages.app — open a chat (no auto-send in Tier B).
"""

from __future__ import annotations

import logging
import urllib.parse

from app.services.macos.scripting import MacScriptError, require_macos, run_applescript

logger = logging.getLogger(__name__)


def _escape(s: str) -> str:
    return s.replace("\\", "\\\\").replace('"', '\\"')


def open_chat(*, buddy: str) -> str:
    """
    Focus Messages and open a conversation with `buddy` (name or handle).
    Does not send text — user confirms in the app.
    """
    require_macos()
    name = (buddy or "").strip()
    if not name:
        raise MacScriptError("messages_open_chat requires buddy")

    if "@" in name or name.replace("+", "").replace("-", "").replace(" ", "").isdigit():
        scheme = f"sms:{urllib.parse.quote(name)}"
        script = f'''
open location "{scheme}"
tell application "Messages" to activate
return "opened"
'''
    else:
        lit = _escape(name)
        script = f'''
tell application "Messages"
    activate
    try
        set targetService to 1st service whose service type = iMessage
        set targetBuddy to buddy "{lit}" of targetService
        open chat targetBuddy
    on error
        try
            set targetBuddy to buddy "{lit}" of service 1
            open chat targetBuddy
        on error errMsg
            error errMsg
        end try
    end try
end tell
return "opened"
'''
    try:
        run_applescript(script, timeout_sec=15.0)
    except MacScriptError:
        logger.exception("messages_open_chat_failed")
        raise
    return f"Opened Messages chat with {name!r}."
