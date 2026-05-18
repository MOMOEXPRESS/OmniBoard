"""
Rule-based comprehension: segment → classify → slot-fill → TaskGraph.
"""

from __future__ import annotations

import re
import uuid
from typing import List, Optional

from app.agents.reasoning.fuzzy_apps import extract_app_phrase, resolve_app_name
from app.services.macos.finder_paths import normalize_folder_phrase
from app.services.macos.installed_apps import resolve_installed_app
from app.agents.reasoning.intent_slots import finalize_graph
from app.agents.reasoning.normalizer import normalize_utterance
from app.agents.reasoning.slot_sanitizer import clean_search_query
from app.agents.reasoning.task_graph import PlannedTask, TaskGraph
from app.agents.reasoning.turn_context import TurnContext
from app.agents.reasoning.time_parse import parse_due_datetime, parse_event_datetime
from app.agents.tools.fast_actions import extract_raw_user_text
from app.services.macos.calendar import detect_range_hint

_SPLIT_RE = re.compile(
    r"\s+(?:and|also|plus|after that|afterwards|finally)\s+|\s*[;,]\s*"
    r"(?=\s*(?:(?:next|then|finally)\s+)?(?:open|launch|start|search|look\s+up|google|add|set|create|remind|leave|write|jot|take|put|show|list|find|directions|what|schedule|book|draft|compose|append))",
    re.I,
)
_THEN_SPLIT = re.compile(r"\s+(?:then|and then)\s+", re.I)

_LAUNCH_ONLY = re.compile(
    r"^\s*(?:please\s+)?(?:open|launch|start)\s+(?:the\s+)?(?P<app>[A-Za-z][A-Za-z0-9\s]{0,40})(?:\s+app)?\s*[!?.]*\s*$",
    re.I,
)
_REMINDER_CREATE = re.compile(
    r"\b(?:add\s+(?:a\s+)?reminder|set\s+(?:a\s+)?reminder|remind\s+me(?:\s+to)?|create\s+(?:a\s+)?reminder|don'?t\s+forget(?:\s+to)?)"
    r"(?:\s+(?:to|about)\b)?\s*(?P<title>[^.!?]+?)(?:\s+at\s+|\s*$)",
    re.I,
)
_REMINDER_SIMPLE = re.compile(
    r"\b(?:add\s+(?:a\s+)?reminder|set\s+(?:a\s+)?reminder|remind\s+me)\b(?P<rest>.+)",
    re.I,
)
_CALENDAR_READ = re.compile(
    r"\b(?:what'?s|what\s+is|show|list|anything)\b.*\b(?:calendar|schedule|agenda)\b"
    r"|\b(?:calendar|schedule|agenda)\b.*\b(?:today|tomorrow|this\s+week)\b"
    r"|\b(?:today|tomorrow|this\s+week)'?s?\s+(?:calendar|schedule)\b",
    re.I,
)
_MAPS_DIR = re.compile(r"\b(?:directions?|navigate)\s+(?:to\s+)?(?P<dest>.+)", re.I)
_MAPS_OPEN = re.compile(r"\b(?:show|open|find)\s+(?P<q>.+?)\s+on\s+(?:the\s+)?maps?\b", re.I)
_CONTACTS = re.compile(r"\b(?:find|search|look\s+up)\s+(?:contact\s+)?(?P<q>[A-Za-z][A-Za-z\s'-]{1,40})", re.I)
_REMINDER_LIST = re.compile(r"\b(?:list|show)\s+(?:my\s+)?reminders?\b", re.I)
_SAFARI_SEARCH = re.compile(
    r"\b(?:search(?:\s+up)?|look\s+up|google)\s+(?:for\s+)?(?P<q>.+?)(?:\s+(?:in|on)\s+safari)?\s*$",
    re.I,
)
_SAFARI_VIA_CHANNEL = re.compile(
    r"\b(?:on|in|using|with)\s+(?:the\s+)?safari\s+"
    r"(?:(?:search(?:\s+up)?|look\s+up|google)\s+)?(?:for\s+)?(?P<q>.+?)\s*$",
    re.I,
)
_SAFARI_USING_TO_SEARCH = re.compile(
    r"\busing\s+safari\s+to\s+(?:search|look\s+up)\s+(?:for\s+)?(?P<q>.+?)\s*$",
    re.I,
)
_SAFARI_SEARCH_TRAILING = re.compile(
    r"\b(?:search|google)\s+(?P<q>.+?)\s+(?:on|in)\s+safari\s*$",
    re.I,
)
_NOTES_CREATE = re.compile(
    r"\b(?:leave|write|jot|take)\s+(?:a\s+)?note(?:\s+(?:about|that|saying))?\s+(?P<body>.+?)\s*$",
    re.I,
)
_NOTES_WRITE_IN = re.compile(
    r"^\s*(?:please\s+)?(?:write|put)\s+(?P<body>.+?)\s+in\s+(?:my\s+)?notes?\s*[!?.]*\s*$",
    re.I,
)
_NOTES_WRITE_NOTE_IN = re.compile(
    r"^\s*(?:please\s+)?write\s+(?:a\s+)?note\s+in\s+(?:my\s+)?notes?\s+"
    r"(?:saying|that says?)\s+(?P<body>.+?)\s*[!?.]*\s*$",
    re.I,
)
_NOTES_SAYING = re.compile(
    r"^\s*(?:please\s+)?(?:leave|write)\s+(?:a\s+)?note\s+(?:saying|that says?)\s+(?P<body>.+?)\s*[!?.]*\s*$",
    re.I,
)
_NOTES_ANAPHORA = re.compile(r"\b(?:add|put)\s+(?:this|that)\s+(?:to|in)\s+notes?\b", re.I)
_COMBINED_SAFARI_SEARCH = re.compile(
    r"open\s+safari\s+and\s+(?:search(?:\s+up)?|look\s+up)\s+(?:for\s+)?(?P<q>.+)",
    re.I,
)
_SAFARI_OPEN_URL = re.compile(
    r"(?:open|go\s+to)\s+(?P<url>https?://\S+|www\.\S+)(?:\s+in\s+safari)?",
    re.I,
)
_OPEN_IN_SAFARI = re.compile(
    r"open\s+(?P<url>https?://\S+|www\.\S+)\s+in\s+safari",
    re.I,
)
_SAFARI_READ_PAGE = re.compile(
    r"\b(?:read|summarize|what(?:'s| is) on)\s+(?:the\s+)?(?:safari\s+)?(?:page|tab|article|site|website)\b",
    re.I,
)
_ORDINAL_INDEX = {
    "first": 1,
    "1st": 1,
    "one": 1,
    "second": 2,
    "2nd": 2,
    "two": 2,
    "third": 3,
    "3rd": 3,
    "three": 3,
    "fourth": 4,
    "4th": 4,
    "fifth": 5,
    "5th": 5,
}
_SAFARI_CLICK_RESULT = re.compile(
    r"\b(?:click|open|press|tap|go to)\s+(?:on\s+)?(?:the\s+)?"
    r"(?:(?P<ord>first|second|third|fourth|fifth|\d+(?:st|nd|rd|th)?)\s+)?"
    r"(?:search\s+)?(?:result|link|entry)\b",
    re.I,
)
_SAFARI_CLICK_TEXT = re.compile(
    r"\b(?:click|press|tap)\s+(?:on\s+)?(?:the\s+)?(?:link\s+)?(?:for\s+|called\s+|named\s+)?(?P<text>.+?)(?:\s+in\s+safari)?\s*$",
    re.I,
)
_SAFARI_CLICK_BUTTON = re.compile(
    r"\b(?:click|press|tap)\s+(?:on\s+)?(?:the\s+)?(?:button\s+)?(?P<text>.+?)(?:\s+button)?\s*$",
    re.I,
)
_CALENDAR_CREATE = re.compile(
    r"\b(?:schedule|book)\s+"
    r"(?:(?:an?\s+)?(?:calendar\s+)?(?:event|meeting|appointment)\s+)?"
    r"(?:for\s+|called\s+|named\s+)?(?P<title>.+?)(?:\s+at\s+|\s+on\s+|\s+tomorrow|\s+today|\s*$)",
    re.I,
)
_CALENDAR_CREATE_EXPLICIT = re.compile(
    r"\b(?:add|create)\s+(?:an?\s+)?(?:calendar\s+)?(?:event|meeting|appointment)\s+"
    r"(?:for\s+|called\s+|named\s+)?(?P<title>.+?)(?:\s+at\s+|\s+on\s+|\s+tomorrow|\s+today|\s*$)",
    re.I,
)
_CALENDAR_CREATE_ALT = re.compile(
    r"\b(?P<title>.+?)\s+(?:on|for)\s+(?:my\s+)?calendar\s+(?:at\s+|tomorrow|today)",
    re.I,
)
_MAIL_UNREAD = re.compile(r"\b(?:any\s+)?unread\s+(?:email|mail|messages?)\b", re.I)
_MAIL_RECENT = re.compile(
    r"\b(?:show|list|read|check)\s+(?:my\s+)?(?:recent|latest)\s+(?:email|mail)\b",
    re.I,
)
_MAIL_COMPOSE = re.compile(
    r"\b(?:draft|compose|write)\s+(?:an?\s+)?(?:e-?mail|mail)\s+(?:to\s+)?(?P<to>[^\s]+(?:\s+[^\s]+)*?)"
    r"(?:\s+(?:about|re:|regarding)\s+(?P<subject>.+?))?\s*$",
    re.I,
)
_MESSAGES_OPEN = re.compile(
    r"\b(?:open|show)\s+(?:the\s+)?(?:chat|conversation|messages?)\s+(?:with\s+)?(?P<who>.+?)\s*$",
    re.I,
)
_MESSAGES_IM = re.compile(
    r"\b(?:text|message|imessage)\s+(?P<who>[A-Za-z][A-Za-z\s'.-]{0,40})(?:\s+(?:saying|that)\s+(?P<body>.+))?\s*$",
    re.I,
)
_NOTES_APPEND = re.compile(
    r"\bappend\s+(?P<body>.+?)\s+to\s+(?:my\s+)?note\s+(?:about\s+|called\s+)?(?P<title>.+?)\s*$",
    re.I,
)
_FINDER_OPEN = re.compile(
    r"\b(?:open|show)\s+(?:the\s+)?(?P<path>.+?)\s+(?:folder|in\s+finder)\b",
    re.I,
)
_FINDER_OPEN_SHORT = re.compile(
    r"\b(?:open|show)\s+(?:my\s+)?(?P<folder>documents|downloads|desktop|home)\b",
    re.I,
)
_FINDER_LIST = re.compile(
    r"\b(?:list|show)\s+(?:what'?s\s+in|files\s+in|contents\s+of)\s+(?:my\s+)?(?P<path>.+?)\s*$",
    re.I,
)
_LIST_INSTALLED = re.compile(
    r"\b(?:list|show)\s+(?:installed\s+)?(?:apps|applications)\b",
    re.I,
)
_WEB_SEARCH_EXPLICIT = re.compile(
    r"\b(?:search|look\s+up)\s+(?:the\s+web|online|on\s+(?:the\s+)?(?:web|internet|google))\s+(?:for\s+)?(?P<q>.+?)\s*$",
    re.I,
)
_WEB_GOOGLE = re.compile(
    r"^\s*(?:please\s+)?google\s+(?:for\s+)?(?P<q>.+?)\s*[!?.]*\s*$",
    re.I,
)
_BROWSER_URL = re.compile(
    r"\b(?:open|go\s+to|visit)\s+(?P<url>https?://\S+|www\.\S+)\s+in\s+(?:the\s+)?browser\s*$",
    re.I,
)
_BROWSER_READ_URL = re.compile(
    r"\b(?:read|summarize|summary\s+of)\s+(?:the\s+)?(?:article|page|site|website)\s+"
    r"(?:at\s+)?(?P<url>https?://\S+|www\.\S+)\s*$",
    re.I,
)
_GMAIL_WEB = re.compile(
    r"\b(?:open|show|go\s+to)\s+(?:my\s+)?gmail(?:\s+in\s+(?:the\s+)?browser)?\b",
    re.I,
)
_SAFARI_IN_SEGMENT = re.compile(r"\b(?:on|in|using|with)\s+(?:the\s+)?safari\b|open\s+safari\b", re.I)
_OPEN_REMINDERS = re.compile(r"^\s*(?:please\s+)?(?:open|launch|start)\s+(?:the\s+)?reminders?\b", re.I)


def segment_utterance(text: str) -> List[str]:
    t = normalize_utterance(text)
    if not t:
        return []
    parts: List[str] = []
    for chunk in _THEN_SPLIT.split(t):
        chunk = chunk.strip()
        if not chunk:
            continue
        sub = [s.strip() for s in _SPLIT_RE.split(chunk) if s.strip()]
        parts.extend(sub)
    return parts if parts else [t]


def _new_id() -> str:
    return uuid.uuid4().hex[:8]


def _parse_reminder_segment(seg: str) -> Optional[PlannedTask]:
    if _OPEN_REMINDERS.match(seg):
        return None
    if not re.match(
        r"^\s*(?:please\s+)?(?:(?:next|then|finally)\s+)?(?:add|set|create|remind|don'?t\s+forget)\b",
        seg,
        re.I,
    ):
        return None
    m = _REMINDER_CREATE.search(seg) or _REMINDER_SIMPLE.search(seg)
    if not m:
        if "reminder" not in seg.lower() and "remind" not in seg.lower():
            return None
        title = seg
    else:
        title = (m.group("title") or m.group("rest") or "").strip()

    if not title.strip():
        return None

    due = parse_due_datetime(seg)
    args: dict = {"title": title}
    if due is not None:
        args["due_iso"] = due.isoformat()

    return PlannedTask(
        id=_new_id(),
        segment_text=seg,
        intent="reminder_create",
        tool="reminders_add",
        arguments=args,
        confidence=0.9,
    )


def _parse_safari_url_segment(seg: str) -> Optional[PlannedTask]:
    m = _OPEN_IN_SAFARI.search(seg) or _SAFARI_OPEN_URL.search(seg)
    if not m:
        return None
    url = (m.group("url") or "").strip()
    if not url:
        return None
    return PlannedTask(
        id=_new_id(),
        segment_text=seg,
        intent="safari_open_url",
        tool="safari_open_url",
        arguments={"url": url, "read_page": True},
        confidence=0.88,
    )


def _ordinal_to_index(word: str) -> Optional[int]:
    w = (word or "").strip().lower()
    if w in _ORDINAL_INDEX:
        return _ORDINAL_INDEX[w]
    m = re.match(r"^(\d+)", w)
    if m:
        return int(m.group(1))
    return None


def _parse_safari_click_segment(seg: str) -> Optional[PlannedTask]:
    if _LAUNCH_ONLY.match(seg) or extract_app_phrase(seg):
        return None
    m = _SAFARI_CLICK_RESULT.search(seg)
    if m:
        ord_word = m.group("ord")
        idx = _ordinal_to_index(ord_word) if ord_word else 1
        return PlannedTask(
            id=_new_id(),
            segment_text=seg,
            intent="safari_click",
            tool="safari_click",
            arguments={"result_index": idx},
            confidence=0.88,
        )
    m = _SAFARI_CLICK_BUTTON.search(seg)
    if m and ("safari" in seg.lower() or "button" in seg.lower()):
        text = (m.group("text") or "").strip()
        if text and len(text) > 1:
            return PlannedTask(
                id=_new_id(),
                segment_text=seg,
                intent="safari_click",
                tool="safari_click",
                arguments={"button_text": text},
                confidence=0.85,
            )
    m = _SAFARI_CLICK_TEXT.search(seg)
    if m:
        text = (m.group("text") or "").strip()
        text = re.sub(r"\s+link\s*$", "", text, flags=re.I).strip()
        if text and len(text) > 2 and "search" not in text.lower()[:12]:
            return PlannedTask(
                id=_new_id(),
                segment_text=seg,
                intent="safari_click",
                tool="safari_click",
                arguments={"link_text": text},
                confidence=0.84,
            )
    return None


def _parse_safari_read_segment(seg: str) -> Optional[PlannedTask]:
    if not _SAFARI_READ_PAGE.search(seg):
        return None
    return PlannedTask(
        id=_new_id(),
        segment_text=seg,
        intent="safari_read_page",
        tool="safari_read_page",
        arguments={},
        confidence=0.85,
    )


def _parse_safari_search_segment(seg: str) -> Optional[PlannedTask]:
    if _SAFARI_CLICK_RESULT.search(seg) or _SAFARI_CLICK_TEXT.search(seg):
        return None
    m = (
        _COMBINED_SAFARI_SEARCH.search(seg)
        or _SAFARI_VIA_CHANNEL.search(seg)
        or _SAFARI_USING_TO_SEARCH.search(seg)
        or _SAFARI_SEARCH_TRAILING.search(seg)
        or _SAFARI_SEARCH.search(seg)
    )
    if not m:
        return None
    q = clean_search_query((m.group("q") or "").strip())
    if not q or len(q) < 2:
        return None
    return PlannedTask(
        id=_new_id(),
        segment_text=seg,
        intent="safari_search",
        tool="safari_search",
        arguments={"query": q, "read_results": True},
        confidence=0.9,
    )


def _collapse_redundant_safari_launch(tasks: List[PlannedTask]) -> List[PlannedTask]:
    """If safari_search is present, drop a redundant launch_app Safari."""
    has_search = any(t.tool == "safari_search" for t in tasks)
    if not has_search:
        return tasks
    return [
        t
        for t in tasks
        if not (
            t.tool == "launch_app"
            and str(t.arguments.get("app_id", "")).strip().lower() == "safari"
        )
    ]


def _parse_launch_segment(seg: str) -> Optional[PlannedTask]:
    # Let Safari search parser handle "open safari and search ..." compounds.
    if re.search(r"\bopen\s+safari\b", seg, re.I) and re.search(r"\b(?:search|look\s+up|google)\b", seg, re.I):
        return None
    app_phrase = extract_app_phrase(seg)
    if not app_phrase:
        m = _LAUNCH_ONLY.match(seg)
        if m:
            app_phrase = m.group("app").strip()
    if not app_phrase:
        return None
    app_phrase = re.sub(r"\s+(?:and|then)\s*$", "", app_phrase, flags=re.I).strip()
    if not app_phrase:
        return None
    canonical, conf = resolve_app_name(app_phrase)
    if canonical:
        return PlannedTask(
            id=_new_id(),
            segment_text=seg,
            intent="launch_app",
            tool="launch_app",
            arguments={"app_id": canonical},
            confidence=conf,
        )
    installed, inst_conf = resolve_installed_app(app_phrase)
    if installed:
        return PlannedTask(
            id=_new_id(),
            segment_text=seg,
            intent="launch_installed",
            tool="launch_installed_app",
            arguments={"app_name": installed},
            confidence=inst_conf,
        )
    return PlannedTask(
        id=_new_id(),
        segment_text=seg,
        intent="launch_app",
        tool="launch_app",
        arguments={"app_id": app_phrase.strip()},
        confidence=0.6,
    )


def _parse_web_tier_d_segment(seg: str) -> Optional[PlannedTask]:
    if _GMAIL_WEB.search(seg):
        return PlannedTask(
            id=_new_id(),
            segment_text=seg,
            intent="gmail_open_web",
            tool="gmail_open_web",
            arguments={},
            confidence=0.88,
        )

    m = _BROWSER_READ_URL.search(seg)
    if m:
        return PlannedTask(
            id=_new_id(),
            segment_text=seg,
            intent="browser_read_page",
            tool="browser_read_page",
            arguments={"url": m.group("url").strip()},
            confidence=0.86,
        )

    m = _BROWSER_URL.search(seg)
    if m and not _SAFARI_IN_SEGMENT.search(seg):
        return PlannedTask(
            id=_new_id(),
            segment_text=seg,
            intent="browser_navigate",
            tool="browser_navigate",
            arguments={"url": m.group("url").strip()},
            confidence=0.85,
        )

    if _SAFARI_IN_SEGMENT.search(seg):
        return None

    m = _WEB_SEARCH_EXPLICIT.search(seg) or _WEB_GOOGLE.search(seg)
    if m:
        q = clean_search_query((m.group("q") or "").strip())
        if q and len(q) >= 2:
            return PlannedTask(
                id=_new_id(),
                segment_text=seg,
                intent="web_search",
                tool="web_search",
                arguments={"query": q, "read_results": True},
                confidence=0.9,
            )
    return None


def _parse_finder_segment(seg: str) -> Optional[PlannedTask]:
    if _LIST_INSTALLED.search(seg):
        return PlannedTask(
            id=_new_id(),
            segment_text=seg,
            intent="list_installed",
            tool="list_installed_apps",
            arguments={"limit": 80},
            confidence=0.9,
        )
    m = _FINDER_LIST.search(seg)
    if m:
        path = normalize_folder_phrase((m.group("path") or "").strip()) or (m.group("path") or "").strip()
        if path:
            return PlannedTask(
                id=_new_id(),
                segment_text=seg,
                intent="finder_list",
                tool="finder_list",
                arguments={"path": path, "limit": 40},
                confidence=0.88,
            )
    m = _FINDER_OPEN.search(seg) or _FINDER_OPEN_SHORT.search(seg)
    if m:
        path = (m.group("path") or m.group("folder") or "").strip()
        path = normalize_folder_phrase(path) or path
        if path or m.group("folder"):
            return PlannedTask(
                id=_new_id(),
                segment_text=seg,
                intent="finder_open",
                tool="finder_open_path",
                arguments={"path": path or "home"},
                confidence=0.88,
            )
    return None


def _parse_segment(seg: str) -> Optional[PlannedTask]:
    seg = seg.strip()
    if not seg:
        return None

    finder = _parse_finder_segment(seg)
    if finder:
        return finder

    web = _parse_web_tier_d_segment(seg)
    if web:
        return web

    cal_create = _parse_calendar_create_segment(seg)
    if cal_create:
        return cal_create

    if _CALENDAR_READ.search(seg):
        return PlannedTask(
            id=_new_id(),
            segment_text=seg,
            intent="calendar_read",
            tool="calendar_list_events",
            arguments={"range_hint": detect_range_hint(seg)},
            confidence=0.92,
        )

    mail = _parse_mail_segment(seg)
    if mail:
        return mail

    msgs = _parse_messages_segment(seg)
    if msgs:
        return msgs

    if _REMINDER_LIST.search(seg):
        return PlannedTask(
            id=_new_id(),
            segment_text=seg,
            intent="reminder_list",
            tool="reminders_list",
            arguments={},
            confidence=0.9,
        )

    rem = _parse_reminder_segment(seg)
    if rem:
        return rem

    note = _parse_notes_segment(seg)
    if note:
        return note

    launch = _parse_launch_segment(seg)
    if launch:
        return launch

    safari_click = _parse_safari_click_segment(seg)
    if safari_click:
        return safari_click

    safari_q = _parse_safari_search_segment(seg)
    if safari_q:
        return safari_q

    safari_url = _parse_safari_url_segment(seg)
    if safari_url:
        return safari_url

    safari_read = _parse_safari_read_segment(seg)
    if safari_read:
        return safari_read

    m = _MAPS_DIR.search(seg)
    if m:
        return PlannedTask(
            id=_new_id(),
            segment_text=seg,
            intent="maps_directions",
            tool="maps_directions",
            arguments={"destination": m.group("dest").strip()},
            confidence=0.88,
        )

    m = _MAPS_OPEN.search(seg)
    if m:
        return PlannedTask(
            id=_new_id(),
            segment_text=seg,
            intent="maps_open",
            tool="maps_open",
            arguments={"query": m.group("q").strip()},
            confidence=0.85,
        )

    m = _CONTACTS.search(seg)
    if m:
        return PlannedTask(
            id=_new_id(),
            segment_text=seg,
            intent="contacts_search",
            tool="contacts_search",
            arguments={"query": m.group("q").strip()},
            confidence=0.85,
        )

    return None


def _parse_calendar_create_segment(seg: str) -> Optional[PlannedTask]:
    if re.search(r"\b(?:what'?s|show|list|anything)\b", seg, re.I):
        return None
    if re.search(r"\b(?:remind|reminder)\b", seg, re.I):
        return None
    m = (
        _CALENDAR_CREATE.search(seg)
        or _CALENDAR_CREATE_EXPLICIT.search(seg)
        or _CALENDAR_CREATE_ALT.search(seg)
    )
    if not m:
        return None
    title = (m.group("title") or "").strip()
    title = re.sub(r"\s+at\s*$", "", title, flags=re.I).strip()
    title = re.sub(r"\s+on\s+tomorrow\s*$", "", title, flags=re.I).strip()
    if not title or len(title) < 2:
        return None
    start = parse_event_datetime(seg)
    args: dict = {"title": title}
    if start is not None:
        args["start_iso"] = start.isoformat()
    return PlannedTask(
        id=_new_id(),
        segment_text=seg,
        intent="calendar_create",
        tool="calendar_create_event",
        arguments=args,
        confidence=0.86,
    )


def _parse_mail_segment(seg: str) -> Optional[PlannedTask]:
    if _MAIL_UNREAD.search(seg):
        return PlannedTask(
            id=_new_id(),
            segment_text=seg,
            intent="mail_unread",
            tool="mail_unread_count",
            arguments={},
            confidence=0.9,
        )
    if _MAIL_RECENT.search(seg):
        return PlannedTask(
            id=_new_id(),
            segment_text=seg,
            intent="mail_list",
            tool="mail_list_recent",
            arguments={"limit": 10},
            confidence=0.88,
        )
    m = _MAIL_COMPOSE.search(seg)
    if m:
        to = (m.group("to") or "").strip()
        subject = (m.group("subject") or "").strip()
        return PlannedTask(
            id=_new_id(),
            segment_text=seg,
            intent="mail_compose",
            tool="mail_compose",
            arguments={"to": to, "subject": subject, "body": ""},
            confidence=0.85,
        )
    return None


def _parse_messages_segment(seg: str) -> Optional[PlannedTask]:
    m = _MESSAGES_OPEN.search(seg) or _MESSAGES_IM.search(seg)
    if not m:
        return None
    who = (m.group("who") or "").strip()
    if not who:
        return None
    return PlannedTask(
        id=_new_id(),
        segment_text=seg,
        intent="messages_open",
        tool="messages_open_chat",
        arguments={"buddy": who},
        confidence=0.84,
    )


def _parse_notes_append_segment(seg: str) -> Optional[PlannedTask]:
    m = _NOTES_APPEND.search(seg)
    if not m:
        return None
    body = (m.group("body") or "").strip()
    title = (m.group("title") or "").strip()
    if not body:
        return None
    return PlannedTask(
        id=_new_id(),
        segment_text=seg,
        intent="notes_append",
        tool="notes_append",
        arguments={"title": title, "body": body},
        confidence=0.87,
    )


def _parse_notes_segment(seg: str) -> Optional[PlannedTask]:
    append = _parse_notes_append_segment(seg)
    if append:
        return append
    body = ""
    m = (
        _NOTES_WRITE_NOTE_IN.match(seg)
        or _NOTES_WRITE_IN.match(seg)
        or _NOTES_SAYING.match(seg)
        or _NOTES_CREATE.search(seg)
    )
    if m:
        body = (m.group("body") or "").strip()
    elif _NOTES_ANAPHORA.search(seg):
        body = ""
    elif re.match(
        r"^(?:please\s+)?(?:leave|write|jot|take)\s+(?:a\s+)?note\s*[!?.]*$",
        seg,
        re.I,
    ):
        body = ""
    else:
        return None
    return PlannedTask(
        id=_new_id(),
        segment_text=seg,
        intent="notes_create",
        tool="notes_create",
        arguments={"title": "", "body": body},
        confidence=0.88,
    )


def comprehend(user_text: str, *, context: TurnContext | None = None) -> TaskGraph:
    raw = extract_raw_user_text(user_text)
    segments = segment_utterance(raw)
    tasks: List[PlannedTask] = []

    for seg in segments:
        task = _parse_segment(seg)
        if task:
            tasks.append(task)

    tasks = _collapse_redundant_safari_launch(tasks)

    if not tasks and raw.strip():
        only = _parse_launch_segment(raw)
        if only:
            tasks.append(only)

    return finalize_graph(TaskGraph(tasks=tasks, raw_text=raw), context=context)


def should_run_deterministic(graph: TaskGraph, *, min_confidence: float = 0.8) -> bool:
    if graph.is_empty:
        return False
    return graph.min_confidence >= min_confidence
