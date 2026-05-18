"""
Search Contacts.app via AppleScript.
"""

from __future__ import annotations

import json
import logging
from dataclasses import asdict, dataclass
from typing import List, Optional

from app.services.macos.scripting import MacScriptError, require_macos, run_applescript

logger = logging.getLogger(__name__)


@dataclass
class ContactMatch:
    name: str
    emails: str
    phones: str

    def to_dict(self) -> dict:
        return asdict(self)


def _escape(s: str) -> str:
    return s.replace("\\", "\\\\").replace('"', '\\"')


def search_contacts(query: str, *, limit: int = 10) -> List[ContactMatch]:
    require_macos()
    q = (query or "").strip()
    if not q:
        raise MacScriptError("contacts_search requires query")
    lim = max(1, min(int(limit), 25))
    q_lit = _escape(q)

    script = f'''
set searchTerm to "{q_lit}"
set eventLimit to {lim}
set out to ""
set n to 0
tell application "Contacts"
    set matches to (every person whose name contains searchTerm)
    repeat with p in matches
        if n ≥ eventLimit then exit repeat
        set nm to name of p
        set em to ""
        try
            repeat with e in emails of p
                set em to em & value of e & ", "
            end repeat
        end try
        set ph to ""
        try
            repeat with phn in phones of p
                set ph to ph & value of phn & ", "
            end repeat
        end try
        set out to out & nm & "|||" & em & "|||" & ph & linefeed
        set n to n + 1
    end repeat
end tell
return out
'''
    try:
        raw = run_applescript(script, timeout_sec=15.0)
    except MacScriptError:
        logger.exception("contacts_search_failed query=%s", q)
        raise

    results: List[ContactMatch] = []
    for line in raw.splitlines():
        if not line.strip():
            continue
        parts = line.split("|||")
        if len(parts) < 1:
            continue
        name = parts[0].strip()
        emails = parts[1].strip().rstrip(", ") if len(parts) > 1 else ""
        phones = parts[2].strip().rstrip(", ") if len(parts) > 2 else ""
        results.append(ContactMatch(name=name, emails=emails, phones=phones))
    return results


def format_contacts_reply(matches: List[ContactMatch], *, query: str) -> str:
    if not matches:
        return f"No contacts matching {query!r}."
    lines = [f"**Contacts** ({len(matches)} match{'es' if len(matches) != 1 else ''}):"]
    for i, c in enumerate(matches, start=1):
        extra = []
        if c.emails:
            extra.append(c.emails)
        if c.phones:
            extra.append(c.phones)
        suffix = f" — {', '.join(extra)}" if extra else ""
        lines.append(f"{i}. **{c.name}**{suffix}")
    return "\n".join(lines)
