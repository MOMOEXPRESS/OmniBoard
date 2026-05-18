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
_IN_RELATIVE = re.compile(
    r"\bin\s+(?P<num>\d{1,3})\s*(?P<unit>minutes?|mins?|hours?|hrs?|hr|min)\b",
    re.I,
)
_IN_HALF_HOUR = re.compile(r"\bin\s+half\s+(?:an\s+)?hour\b", re.I)
_IN_COUPLE_HOURS = re.compile(r"\bin\s+(?:a\s+)?couple\s+of\s+hours?\b", re.I)
_IN_FEW_MINUTES = re.compile(r"\bin\s+(?:a\s+)?few\s+minutes?\b", re.I)
_NEXT_WEEKDAY = re.compile(
    r"\bnext\s+(?P<day>monday|tuesday|wednesday|thursday|friday|saturday|sunday)\b",
    re.I,
)
_THIS_WEEKDAY = re.compile(
    r"\bthis\s+(?P<day>monday|tuesday|wednesday|thursday|friday|saturday|sunday)\b",
    re.I,
)
_WEEKDAY = re.compile(
    r"\b(?:on\s+)?(?P<day>monday|tuesday|wednesday|thursday|friday|saturday|sunday)\b",
    re.I,
)
_TONIGHT = re.compile(r"\b(?:tonight|this evening)\b", re.I)
_THIS_WEEKEND = re.compile(r"\bthis\s+weekend\b", re.I)
_NOON = re.compile(r"\bnoon\b", re.I)
_MIDNIGHT = re.compile(r"\bmidnight\b", re.I)
_QUARTER_PAST = re.compile(
    r"\bquarter\s+past\s+(?P<h>\d{1,2})(?:\s*(?P<ampm>am|pm))?\b",
    re.I,
)
_HALF_PAST = re.compile(
    r"\bhalf\s+past\s+(?P<h>\d{1,2})(?:\s*(?P<ampm>am|pm))?\b",
    re.I,
)
_QUARTER_TO = re.compile(
    r"\bquarter\s+to\s+(?P<h>\d{1,2})(?:\s*(?P<ampm>am|pm))?\b",
    re.I,
)
_WEEKDAY_INDEX = {
    "monday": 0,
    "tuesday": 1,
    "wednesday": 2,
    "thursday": 3,
    "friday": 4,
    "saturday": 5,
    "sunday": 6,
}
_MORNING = re.compile(r"\b(?:morning|first thing)\b", re.I)
_AFTERNOON = re.compile(r"\bafternoon\b", re.I)
_EVENING = re.compile(r"\bevening\b", re.I)
_EOD = re.compile(r"\b(?:eod|end of day|close of business|cob)\b", re.I)
_NEXT_WEEK = re.compile(r"\bnext\s+week\b", re.I)
_THIS_WEEK = re.compile(r"\bthis\s+week\b", re.I)


def _daypart_default_hour(seg: str) -> Optional[int]:
    if _EOD.search(seg):
        return 17
    if _MORNING.search(seg):
        return 9
    if _AFTERNOON.search(seg):
        return 15
    if _TONIGHT.search(seg) or _EVENING.search(seg):
        return 20
    return None


def _next_weekday_from(base_day: datetime, target_name: str, *, force_next_week: bool) -> datetime:
    target = _WEEKDAY_INDEX[target_name.lower()]
    delta = (target - base_day.weekday()) % 7
    if force_next_week and delta == 0:
        delta = 7
    return base_day + timedelta(days=delta)


def parse_due_datetime(segment: str, *, base: Optional[datetime] = None) -> Optional[datetime]:
    """
  Extract due date/time from a segment. Uses today in local TZ when only time given.
  """
    seg = segment or ""
    now = base or datetime.now(_local_tz())
    if now.tzinfo is None:
        now = now.replace(tzinfo=_local_tz())

    lower = seg.lower()
    if _IN_COUPLE_HOURS.search(seg):
        return now + timedelta(hours=2)
    if _IN_FEW_MINUTES.search(seg):
        return now + timedelta(minutes=5)
    if _IN_HALF_HOUR.search(seg):
        return now + timedelta(minutes=30)

    rel = _IN_RELATIVE.search(seg)
    if rel:
        num = int(rel.group("num"))
        unit = (rel.group("unit") or "").lower()
        if "hour" in unit or unit in {"hr", "hrs"}:
            return now + timedelta(hours=num)
        return now + timedelta(minutes=num)

    day = now
    if "tomorrow" in lower:
        day = day + timedelta(days=1)
    elif _NEXT_WEEK.search(seg):
        day = day + timedelta(days=7)
    elif _THIS_WEEK.search(seg):
        day = day
    elif _THIS_WEEKEND.search(seg):
        target = _WEEKDAY_INDEX["saturday"]
        delta = (target - now.weekday()) % 7
        day = now + timedelta(days=delta)
    else:
        m_next = _NEXT_WEEKDAY.search(seg)
        if m_next:
            day = _next_weekday_from(now, m_next.group("day"), force_next_week=True)
        else:
            m_this = _THIS_WEEKDAY.search(seg)
            if m_this:
                day = _next_weekday_from(now, m_this.group("day"), force_next_week=False)
            m_weekday = _WEEKDAY.search(seg) if not m_this else None
            if m_weekday:
                day = _next_weekday_from(now, m_weekday.group("day"), force_next_week=False)

    if _NOON.search(seg):
        return datetime.combine(day.date(), time(12, 0), tzinfo=now.tzinfo)
    if _MIDNIGHT.search(seg):
        return datetime.combine(day.date(), time(0, 0), tzinfo=now.tzinfo)

    m_quarter_past = _QUARTER_PAST.search(seg)
    if m_quarter_past:
        h = int(m_quarter_past.group("h"))
        ampm = (m_quarter_past.group("ampm") or "").lower() or None
        if ampm == "pm" and h < 12:
            h += 12
        elif ampm == "am" and h == 12:
            h = 0
        elif ampm is None and h <= 7:
            h += 12
        return datetime.combine(day.date(), time(h, 15), tzinfo=now.tzinfo)

    m_half_past = _HALF_PAST.search(seg)
    if m_half_past:
        h = int(m_half_past.group("h"))
        ampm = (m_half_past.group("ampm") or "").lower() or None
        if ampm == "pm" and h < 12:
            h += 12
        elif ampm == "am" and h == 12:
            h = 0
        elif ampm is None and h <= 7:
            h += 12
        return datetime.combine(day.date(), time(h, 30), tzinfo=now.tzinfo)

    m_quarter_to = _QUARTER_TO.search(seg)
    if m_quarter_to:
        h = int(m_quarter_to.group("h")) - 1
        if h <= 0:
            h = 12
        ampm = (m_quarter_to.group("ampm") or "").lower() or None
        if ampm == "pm" and h < 12:
            h += 12
        elif ampm == "am" and h == 12:
            h = 0
        elif ampm is None and h <= 7:
            h += 12
        return datetime.combine(day.date(), time(h, 45), tzinfo=now.tzinfo)

    h: int
    minute: int
    ampm: Optional[str] = None

    m = _AT_TIME.search(seg)
    if m:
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
            due = datetime.combine(day.date(), time(h, minute), tzinfo=now.tzinfo)
        except ValueError:
            return None
        return due

    if _TONIGHT.search(seg):
        return datetime.combine(day.date(), time(20, 0), tzinfo=now.tzinfo)

    # If only a day-word was provided ("tomorrow"), still return a deterministic due time.
    daypart_hour = _daypart_default_hour(seg)
    if daypart_hour is not None:
        return datetime.combine(day.date(), time(daypart_hour, 0), tzinfo=now.tzinfo)

    if (
        "tomorrow" in lower
        or "today" in lower
        or _NEXT_WEEK.search(seg)
        or _THIS_WEEK.search(seg)
        or _THIS_WEEKEND.search(seg)
        or _NEXT_WEEKDAY.search(seg)
        or _THIS_WEEKDAY.search(seg)
        or _WEEKDAY.search(seg)
    ):
        return datetime.combine(day.date(), time(9, 0), tzinfo=now.tzinfo)

    return None


def parse_event_datetime(segment: str) -> Optional[datetime]:
    """Parse start time for calendar events (today/tomorrow/next weekday + time)."""
    seg = segment or ""
    now = datetime.now(_local_tz())
    return parse_due_datetime(seg, base=now)


def format_due_for_user(due: datetime) -> str:
    local = due.astimezone(_local_tz())
    return local.strftime("%-I:%M %p").replace(" 0", " ") if hasattr(local, "strftime") else str(due)
