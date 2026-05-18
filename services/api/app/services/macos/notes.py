"""
Notes.app — create notes via AppleScript.
"""

from __future__ import annotations

import logging

from app.services.macos.scripting import MacScriptError, require_macos, run_applescript

logger = logging.getLogger(__name__)


def _escape(s: str) -> str:
    return s.replace("\\", "\\\\").replace('"', '\\"')


def create_note(*, title: str, body: str = "") -> str:
    require_macos()
    t = (title or "").strip()
    b = (body or t).strip()
    if not t and not b:
        raise MacScriptError("notes_create requires title or body")
    if not t:
        t = b[:120]
    title_lit = _escape(t)
    body_lit = _escape(b)

    script = f'''
set noteTitle to "{title_lit}"
set noteBody to "{body_lit}"
tell application "Notes"
    set newNote to make new note with properties {{body:noteBody}}
    try
        set name of newNote to noteTitle
    end try
end tell
return noteTitle
'''
    try:
        run_applescript(script, timeout_sec=15.0)
    except MacScriptError:
        logger.exception("notes_create_failed")
        raise
    return t


def append_to_note(*, title: str, body: str) -> str:
    """Append text to the first note whose name contains `title`, or create one."""
    require_macos()
    needle = (title or "").strip()
    chunk = (body or "").strip()
    if not chunk:
        raise MacScriptError("notes_append requires body")
    if not needle:
        needle = chunk[:60]

    title_lit = _escape(needle)
    body_lit = _escape(chunk)

    script = f'''
set needle to "{title_lit}"
set chunk to "{body_lit}"
set found to false
tell application "Notes"
    repeat with n in notes
        try
            set nm to name of n
            if nm contains needle then
                set b to body of n
                if b is missing value then set b to ""
                set body of n to b & linefeed & chunk
                set found to true
                exit repeat
            end if
        end try
    end repeat
    if not found then
        set newNote to make new note with properties {{body:chunk}}
        try
            set name of newNote to needle
        end try
    end if
end tell
return needle
'''
    try:
        run_applescript(script, timeout_sec=15.0)
    except MacScriptError:
        logger.exception("notes_append_failed")
        raise
    return needle
