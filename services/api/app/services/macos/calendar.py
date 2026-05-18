"""
Read Calendar.app events via AppleScript (local, no cloud OAuth required).
"""

from __future__ import annotations

import logging
import re
from dataclasses import asdict, dataclass
from datetime import datetime, timedelta
from typing import List, Optional
from zoneinfo import ZoneInfo

from app.services.macos.scripting import MacScriptError, require_macos, run_applescript

logger = logging.getLogger(__name__)

_DEFAULT_TZ = ZoneInfo("America/Los_Angeles")


@dataclass
class CalendarEvent:
    calendar: str
    title: str
    start: str
    end: str
    location: str = ""

    def to_dict(self) -> dict:
        return asdict(self)


def _local_tz() -> ZoneInfo:
    try:
        return datetime.now().astimezone().tzinfo or _DEFAULT_TZ  # type: ignore[return-value]
    except Exception:  # noqa: BLE001
        return _DEFAULT_TZ


def _applescript_date_literal(dt: datetime) -> str:
    """Build a string Calendar.app accepts in `date \"...\"` literals."""
    local = dt.astimezone(_local_tz()) if dt.tzinfo else dt.replace(tzinfo=_local_tz())
    hour = int(local.strftime("%I"))
    return (
        f"{local.strftime('%A')}, {local.strftime('%B')} {local.day}, {local.year} "
        f"{hour}:{local.strftime('%M')}:{local.strftime('%S')} {local.strftime('%p')}"
    )


def _escape_as(s: str) -> str:
    return s.replace("\\", "\\\\").replace('"', '\\"')


def resolve_range(
    *,
    range_hint: Optional[str] = None,
    start_iso: Optional[str] = None,
    end_iso: Optional[str] = None,
) -> tuple[datetime, datetime]:
    tz = _local_tz()
    now = datetime.now(tz=tz)
    start_of_today = now.replace(hour=0, minute=0, second=0, microsecond=0)

    hint = (range_hint or "").strip().lower()
    if start_iso and end_iso:
        start = datetime.fromisoformat(start_iso.replace("Z", "+00:00"))
        end = datetime.fromisoformat(end_iso.replace("Z", "+00:00"))
        if start.tzinfo is None:
            start = start.replace(tzinfo=tz)
        if end.tzinfo is None:
            end = end.replace(tzinfo=tz)
        return start, end

    if hint in {"tomorrow", "next_day"}:
        start = start_of_today + timedelta(days=1)
        end = start + timedelta(days=1) - timedelta(seconds=1)
        return start, end
    if hint in {"week", "this_week", "next_7_days"}:
        start = start_of_today
        end = start + timedelta(days=7)
        return start, end
    # default: today
    start = start_of_today
    end = start + timedelta(days=1) - timedelta(seconds=1)
    return start, end


def list_events(
    *,
    range_hint: Optional[str] = None,
    start_iso: Optional[str] = None,
    end_iso: Optional[str] = None,
    limit: int = 25,
) -> List[CalendarEvent]:
    """
    Return calendar events between start and end (inclusive), up to `limit`.
    """
    require_macos()
    start, end = resolve_range(range_hint=range_hint, start_iso=start_iso, end_iso=end_iso)
    lim = max(1, min(int(limit), 50))
    start_lit = _escape_as(_applescript_date_literal(start))
    end_lit = _escape_as(_applescript_date_literal(end))

    script = f'''
set startDate to date "{start_lit}"
set endDate to date "{end_lit}"
set eventLimit to {lim}
set out to ""
set n to 0
tell application "Calendar"
    repeat with cal in calendars
        if n ≥ eventLimit then exit repeat
        try
            set evts to every event of cal whose start date ≥ startDate and start date ≤ endDate
            repeat with e in evts
                if n ≥ eventLimit then exit repeat
                set t to summary of e
                if t is missing value then set t to "(no title)"
                set cn to name of cal
                set sd to start date of e
                set ed to end date of e
                set loc to location of e
                if loc is missing value then set loc to ""
                set out to out & cn & "|||" & t & "|||" & (sd as string) & "|||" & (ed as string) & "|||" & loc & linefeed
                set n to n + 1
            end repeat
        end try
    end repeat
end tell
return out
'''
    try:
        raw = run_applescript(script, timeout_sec=20.0)
    except MacScriptError:
        logger.exception("calendar_list_failed")
        raise

    events: List[CalendarEvent] = []
    for line in raw.splitlines():
        if not line.strip():
            continue
        parts = line.split("|||")
        if len(parts) < 4:
            continue
        cal_name, title, start_s, end_s = parts[0], parts[1], parts[2], parts[3]
        loc = parts[4] if len(parts) > 4 else ""
        events.append(
            CalendarEvent(
                calendar=cal_name.strip(),
                title=title.strip(),
                start=start_s.strip(),
                end=end_s.strip(),
                location=loc.strip(),
            )
        )
    events.sort(key=lambda e: e.start)
    return events[:lim]


def format_events_reply(events: List[CalendarEvent], *, label: str = "Calendar") -> str:
    if not events:
        return f"No events on your {label}."
    lines = [f"**{label}** ({len(events)} event{'s' if len(events) != 1 else ''}):"]
    for i, ev in enumerate(events, start=1):
        loc = f" — {ev.location}" if ev.location else ""
        lines.append(f"{i}. {ev.start} · **{ev.title}** ({ev.calendar}){loc}")
    return "\n".join(lines)


_CALENDAR_QUERY_RE = re.compile(
    r"\b(what'?s|what is|show|list|anything|any)\b.*\b(calendar|schedule|agenda)\b"
    r"|\b(calendar|schedule|agenda)\b.*\b(today|tomorrow|this week)\b"
    r"|\b(today|tomorrow|this week)'?s?\s+(calendar|schedule)\b",
    re.I,
)


def detect_range_hint(text: str) -> str:
    t = text.lower()
    if "tomorrow" in t:
        return "tomorrow"
    if "this week" in t or "next 7 days" in t:
        return "week"
    return "today"


def create_event(
    *,
    title: str,
    start_iso: Optional[str] = None,
    end_iso: Optional[str] = None,
    calendar_name: Optional[str] = None,
    location: str = "",
    duration_minutes: int = 60,
) -> str:
    """Create a calendar event (user should confirm in Calendar if needed)."""
    require_macos()
    t = (title or "").strip()
    if not t:
        raise MacScriptError("calendar_create_event requires title")

    if start_iso:
        start = datetime.fromisoformat(start_iso.replace("Z", "+00:00"))
        if start.tzinfo is None:
            start = start.replace(tzinfo=_local_tz())
    else:
        tz = _local_tz()
        start = datetime.now(tz=tz) + timedelta(hours=1)
        start = start.replace(minute=0, second=0, microsecond=0)

    if end_iso:
        end = datetime.fromisoformat(end_iso.replace("Z", "+00:00"))
        if end.tzinfo is None:
            end = end.replace(tzinfo=_local_tz())
    else:
        end = start + timedelta(minutes=max(15, int(duration_minutes)))

    start_lit = _escape_as(_applescript_date_literal(start))
    end_lit = _escape_as(_applescript_date_literal(end))
    title_lit = _escape_as(t)
    loc_lit = _escape_as((location or "").strip())
    cal = _escape_as((calendar_name or "").strip())

    cal_target = 'calendar 1'
    if cal:
        cal_target = f'calendar "{cal}"'

    script = f'''
set startDate to date "{start_lit}"
set endDate to date "{end_lit}"
tell application "Calendar"
    tell {cal_target}
        make new event with properties {{summary:"{title_lit}", start date:startDate, end date:endDate, location:"{loc_lit}"}}
    end tell
    activate
end tell
return "{title_lit}"
'''
    try:
        run_applescript(script, timeout_sec=20.0)
    except MacScriptError:
        logger.exception("calendar_create_failed")
        raise
    return t


def try_calendar_query_reply(user_text: str) -> Optional[str]:
    """Instant calendar read for common phrasing — no Ollama."""
    text = (user_text or "").strip()
    if not _CALENDAR_QUERY_RE.search(text):
        return None
    try:
        hint = detect_range_hint(text)
        events = list_events(range_hint=hint, limit=20)
        label = {"today": "calendar today", "tomorrow": "calendar tomorrow", "week": "calendar this week"}.get(
            hint, "calendar"
        )
        return format_events_reply(events, label=label)
    except MacScriptError as exc:
        return (
            f"I couldn't read Calendar: {exc}. "
            "Grant Automation access for Omniboard → Calendar in System Settings → Privacy & Security."
        )
