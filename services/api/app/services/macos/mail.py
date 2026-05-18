"""
Mail.app — unread count, recent messages, compose draft (never auto-send).
"""

from __future__ import annotations

import logging
from dataclasses import asdict, dataclass
from typing import List, Optional

from app.services.macos.scripting import MacScriptError, require_macos, run_applescript

logger = logging.getLogger(__name__)


@dataclass
class MailMessage:
    subject: str
    sender: str
    date: str

    def to_dict(self) -> dict:
        return asdict(self)


def _escape(s: str) -> str:
    return s.replace("\\", "\\\\").replace('"', '\\"')


def unread_count() -> int:
    require_macos()
    script = '''
tell application "Mail"
    try
        return unread count of inbox
    on error
        return 0
    end try
end tell
'''
    try:
        raw = run_applescript(script, timeout_sec=12.0)
        return max(0, int(raw.strip() or "0"))
    except MacScriptError:
        logger.exception("mail_unread_failed")
        raise


def list_recent(*, limit: int = 10) -> List[MailMessage]:
    require_macos()
    lim = max(1, min(int(limit), 25))
    script = f'''
set eventLimit to {lim}
set out to ""
set n to 0
tell application "Mail"
    try
        set msgs to messages of inbox
        repeat with m in msgs
            if n ≥ eventLimit then exit repeat
            set subj to subject of m
            if subj is missing value then set subj to "(no subject)"
            set snd to sender of m
            if snd is missing value then set snd to ""
            set dt to date received of m
            if dt is missing value then set dt to ""
            set out to out & subj & "|||" & snd & "|||" & (dt as string) & linefeed
            set n to n + 1
        end repeat
    end try
end tell
return out
'''
    try:
        raw = run_applescript(script, timeout_sec=20.0)
    except MacScriptError:
        logger.exception("mail_list_recent_failed")
        raise

    items: List[MailMessage] = []
    for line in raw.splitlines():
        if not line.strip():
            continue
        parts = line.split("|||")
        if len(parts) < 2:
            continue
        items.append(
            MailMessage(
                subject=parts[0].strip(),
                sender=parts[1].strip(),
                date=parts[2].strip() if len(parts) > 2 else "",
            )
        )
    return items


def compose_draft(
    *,
    to: Optional[str] = None,
    subject: str = "",
    body: str = "",
) -> str:
    """Open a new Mail draft (visible). Does not send."""
    require_macos()
    subj = _escape((subject or "").strip())
    content = _escape((body or "").strip())
    to_addr = _escape((to or "").strip())

    recipient_block = ""
    if to_addr:
        recipient_block = f'''
    try
        make new to recipient at end of to recipients of newMessage with properties {{address:"{to_addr}"}}
    end try
'''

    script = f'''
tell application "Mail"
    set newMessage to make new outgoing message with properties {{subject:"{subj}", content:"{content}", visible:true}}
    tell newMessage
{recipient_block}
    end tell
    activate
end tell
return "draft"
'''
    try:
        run_applescript(script, timeout_sec=18.0)
    except MacScriptError:
        logger.exception("mail_compose_failed")
        raise
    return "Opened a draft in Mail — review and send when ready."


def format_recent_reply(messages: List[MailMessage]) -> str:
    if not messages:
        return "No recent messages in your inbox."
    lines = [f"**Recent mail** ({len(messages)}):"]
    for i, m in enumerate(messages, start=1):
        when = f" · {m.date}" if m.date else ""
        lines.append(f"{i}. **{m.subject}** — {m.sender}{when}")
    return "\n".join(lines)
