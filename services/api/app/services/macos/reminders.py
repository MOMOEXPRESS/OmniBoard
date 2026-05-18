"""
Reminders.app — list and add items via AppleScript.
"""

from __future__ import annotations

import json
import logging
from dataclasses import asdict, dataclass
from datetime import datetime
from typing import List, Optional
from zoneinfo import ZoneInfo

from app.services.macos.scripting import MacScriptError, require_macos, run_applescript

logger = logging.getLogger(__name__)


@dataclass
class ReminderItem:
    name: str
    list_name: str
    due: str
    completed: bool

    def to_dict(self) -> dict:
        return asdict(self)


def _escape(s: str) -> str:
    return s.replace("\\", "\\\\").replace('"', '\\"')


def list_reminders(*, list_name: Optional[str] = None, limit: int = 20, include_completed: bool = False) -> List[ReminderItem]:
    require_macos()
    lim = max(1, min(int(limit), 50))
    list_filter = _escape(list_name.strip()) if list_name and list_name.strip() else ""
    show_done = "true" if include_completed else "false"

    script = f'''
set eventLimit to {lim}
set showCompleted to {show_done}
set filterList to "{list_filter}"
set out to ""
set n to 0
tell application "Reminders"
    repeat with lst in lists
        if filterList is not "" and name of lst is not filterList then
            -- skip
        else
            repeat with r in (reminders of lst)
                if n ≥ eventLimit then exit repeat
                set done to completed of r
                if showCompleted or (done is false) then
                    set nm to name of r
                    set ln to name of lst
                    set dueStr to ""
                    try
                        set dd to due date of r
                        if dd is not missing value then set dueStr to dd as string
                    end try
                    set out to out & nm & "|||" & ln & "|||" & dueStr & "|||" & done & linefeed
                    set n to n + 1
                end if
            end repeat
        end if
        if n ≥ eventLimit then exit repeat
    end repeat
end tell
return out
'''
    try:
        raw = run_applescript(script, timeout_sec=20.0)
    except MacScriptError:
        logger.exception("reminders_list_failed")
        raise

    items: List[ReminderItem] = []
    for line in raw.splitlines():
        if not line.strip():
            continue
        parts = line.split("|||")
        if len(parts) < 4:
            continue
        items.append(
            ReminderItem(
                name=parts[0].strip(),
                list_name=parts[1].strip(),
                due=parts[2].strip(),
                completed=str(parts[3]).strip().lower() in {"true", "yes"},
            )
        )
    return items[:lim]


def _applescript_date_literal(dt: datetime) -> str:
    local = dt.astimezone() if dt.tzinfo else dt.replace(tzinfo=ZoneInfo("UTC"))
    hour = int(local.strftime("%I"))
    return (
        f"{local.strftime('%A')}, {local.strftime('%B')} {local.day}, {local.year} "
        f"{hour}:{local.strftime('%M')}:{local.strftime('%S')} {local.strftime('%p')}"
    )


def add_reminder(
    title: str,
    *,
    list_name: Optional[str] = None,
    body: Optional[str] = None,
    due_iso: Optional[str] = None,
) -> str:
    require_macos()
    t = (title or "").strip()
    if not t:
        raise MacScriptError("reminders_add requires title")
    t_lit = _escape(t)
    body_lit = _escape((body or "").strip())
    list_lit = _escape((list_name or "").strip())
    due_lit: Optional[str] = None
    if due_iso and due_iso.strip():
        try:
            due_dt = datetime.fromisoformat(due_iso.replace("Z", "+00:00"))
            due_lit = _escape(_applescript_date_literal(due_dt))
        except ValueError:
            due_lit = None

    if due_lit:
        script = f'''
set reminderTitle to "{t_lit}"
set reminderBody to "{body_lit}"
set targetList to "{list_lit}"
set dueDate to date "{due_lit}"
tell application "Reminders"
    if targetList is not "" then
        set theList to first list whose name is targetList
    else
        set theList to default list
    end if
    set newReminder to make new reminder at end of reminders of theList with properties {{name:reminderTitle}}
    if reminderBody is not "" then
        set body of newReminder to reminderBody
    end if
    set due date of newReminder to dueDate
end tell
return "ok"
'''
    else:
        script = f'''
set reminderTitle to "{t_lit}"
set reminderBody to "{body_lit}"
set targetList to "{list_lit}"
tell application "Reminders"
    if targetList is not "" then
        set theList to first list whose name is targetList
    else
        set theList to default list
    end if
    set newReminder to make new reminder at end of reminders of theList with properties {{name:reminderTitle}}
    if reminderBody is not "" then
        set body of newReminder to reminderBody
    end if
end tell
return "ok"
'''

    run_applescript(script, timeout_sec=15.0)
    where = f" in {list_name}" if list_name and list_name.strip() else ""
    due_note = " with due time" if due_lit else ""
    return f"Added reminder {t!r}{where}{due_note}."


def format_reminders_reply(items: List[ReminderItem]) -> str:
    if not items:
        return "No open reminders."
    lines = [f"**Reminders** ({len(items)}):"]
    for i, r in enumerate(items, start=1):
        due = f" (due {r.due})" if r.due else ""
        done = " ✓" if r.completed else ""
        lines.append(f"{i}. {r.name}{done} — {r.list_name}{due}")
    return "\n".join(lines)
