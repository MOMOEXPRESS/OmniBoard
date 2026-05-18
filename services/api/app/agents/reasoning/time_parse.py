"""Parse informal due times from reminder segments."""

from __future__ import annotations

import re
from datetime import datetime, time, timedelta
from typing import Optional
from zoneinfo import ZoneInfo


def _local_tz() -> ZoneInfo:
    try:
        tz = datetime.now().astimezone().tzinfo
        if tz is not None:
            return tz  # type: ignore[return-value]
    except Exception:  # noqa: BLE001
        pass
    return ZoneInfo("UTC")


_AT_TIME = re.compile(
    r"\bat\s+"
    r"(?P<h1>\d{1,2})[:.]?(?P<m1>\d{2})?\s*(?P<ampm>am|pm)?"
    r"|\bat\s+(?P<h2>\d{3,4})\s*(?P<ampm2>am|pm)?",
    re.I,
)


def parse_due_datetime(segment: str, *, base: Optional[datetime] = None) -> Optional[datetime]:
    """
  Extract due date/time from a segment. Uses today in local TZ when only time given.
  """
    seg = segment or ""
    now = base or datetime.now(_local_tz())
    if now.tzinfo is None:
        now = now.replace(tzinfo=_local_tz())

    m = _AT_TIME.search(seg)
    if not m:
        return None

    h: int
    minute: int
    ampm: Optional[str] = None

    if m.group("h1"):
        h = int(m.group("h1"))
        minute = int(m.group("m1") or 0)
        ampm = (m.group("ampm") or "").lower() or None
    else:
        raw = m.group("h2") or ""
        ampm = (m.group("ampm2") or "").lower() or None
        if len(raw) == 3:
            h = int(raw[0])
            minute = int(raw[1:])
        elif len(raw) == 4:
            h = int(raw[:2])
            minute = int(raw[2:])
        else:
            return None

    if ampm == "pm" and h < 12:
        h += 12
    elif ampm == "am" and h == 12:
        h = 0
    elif ampm is None and h <= 7:
        # "at 3:50" without am/pm → assume PM for hours 1–7, else 24h style
        if h < 12:
            h += 12

    try:
        due = datetime.combine(now.date(), time(h, minute), tzinfo=now.tzinfo)
    except ValueError:
        return None
    return due


def parse_event_datetime(segment: str) -> Optional[datetime]:
    """Parse start time for calendar events (today/tomorrow + at HH:MM)."""
    seg = segment or ""
    now = datetime.now(_local_tz())
    lower = seg.lower()
    day = now.date()
    if "tomorrow" in lower:
        day = day + timedelta(days=1)
    base = datetime.combine(day, time(9, 0), tzinfo=now.tzinfo)
    cleaned = re.sub(r"\b(?:tomorrow|today)\b", "", seg, flags=re.I)
    due = parse_due_datetime(cleaned, base=base)
    if due:
        if due.date() < day:
            due = due.replace(year=day.year, month=day.month, day=day.day)
        elif due.date() != day and "tomorrow" in lower:
            due = due.replace(year=day.year, month=day.month, day=day.day)
        return due
    if "tomorrow" in lower or "today" in lower:
        return base
    return None


def format_due_for_user(due: datetime) -> str:
    local = due.astimezone(_local_tz())
    return local.strftime("%-I:%M %p").replace(" 0", " ") if hasattr(local, "strftime") else str(due)
