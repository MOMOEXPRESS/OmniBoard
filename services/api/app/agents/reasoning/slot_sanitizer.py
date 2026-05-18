"""
Strip command boilerplate and channel words from tool slots (search queries, reminder titles).

Voice transcripts often include meta-phrasing ("on Safari", "add a reminder to…")
that must not be passed to Google or written into Reminders.
"""

from __future__ import annotations

import re
from typing import List, Optional, Sequence

# Browser / app channel — means "use this app", not part of the search query.
_CHANNEL_SAFARI = re.compile(
    r"^(?:please\s+)?(?:(?:search|look(?:\s+up)?|google)\s+)?(?:for\s+)?"
    r"(?:on|in|using|with)\s+(?:the\s+)?safari\s+",
    re.I,
)
_TRAILING_CHANNEL_SAFARI = re.compile(r"\s+(?:on|in|using|with)\s+(?:the\s+)?safari\s*$", re.I)
_INLINE_CHANNEL_SAFARI = re.compile(r"\s+(?:on|in|using|with)\s+(?:the\s+)?safari\s+", re.I)
_CHANNEL_WEB = re.compile(
    r"^(?:please\s+)?(?:(?:search|look(?:\s+up)?|google)\s+)?(?:for\s+)?"
    r"(?:on|in)\s+(?:the\s+)?(?:web|internet|google)\s+",
    re.I,
)
_TRAILING_CHANNEL_WEB = re.compile(
    r"\s+(?:on|in)\s+(?:the\s+)?(?:web|internet|google)\s*$",
    re.I,
)

_REMINDER_PREFIXES = (
    "please add a reminder to",
    "please add reminder to",
    "add a reminder to",
    "add reminder to",
    "add a reminder",
    "add reminder",
    "create a reminder to",
    "create reminder to",
    "create a reminder",
    "remind me to",
    "remind me about",
    "remind me",
    "don't forget to",
    "dont forget to",
    "set a reminder to",
    "set reminder to",
)

_META_TITLE_RE = re.compile(
    r"^(?:to\s+)?(?:add\s+(?:a\s+)?reminder(?:\s+to)?|remind\s+me(?:\s+to)?)\s+",
    re.I,
)

_ANAPHORA_RE = re.compile(
    r"^(?:to\s+)?(?:do|complete|finish)\s+(?:this|that|it)(?:\s+task)?\s*",
    re.I,
)

_NOTE_PREFIXES = (
    "please leave a note about",
    "please leave a note",
    "leave a note about",
    "leave a note",
    "write a note in notes about",
    "write a note in notes",
    "write in notes about",
    "write in notes",
    "write a note about",
    "write a note",
    "jot down",
    "take a note about",
    "take a note",
    "add to notes",
    "put in notes",
)

# Patterns to recover search topics from prior turns or compound utterances.
_QUERY_EXTRACTORS = (
    re.compile(
        r"\b(?:search(?:\s+up)?|look\s+up|google)\s+(?:for\s+)?(?P<q>.+?)(?:\s+(?:in|on)\s+safari)?\s*$",
        re.I,
    ),
    re.compile(
        r"\b(?:on|in|using|with)\s+(?:the\s+)?safari\s+"
        r"(?:(?:search(?:\s+up)?|look\s+up|google)\s+)?(?:for\s+)?(?P<q>.+?)\s*$",
        re.I,
    ),
    re.compile(
        r"\b(?:search|google)\s+(?P<q>.+?)\s+(?:on|in)\s+safari\s*$",
        re.I,
    ),
    re.compile(
        r"open\s+safari\s+and\s+(?:search(?:\s+up)?|look\s+up)\s+(?:for\s+)?(?P<q>.+)",
        re.I,
    ),
)


def clean_search_query(query: str) -> str:
    """Remove Safari-as-channel phrasing; keep the actual search subject."""
    q = (query or "").strip()
    if not q:
        return q
    q = _CHANNEL_SAFARI.sub("", q)
    q = _CHANNEL_WEB.sub("", q)
    q = _INLINE_CHANNEL_SAFARI.sub(" ", q)
    q = _TRAILING_CHANNEL_SAFARI.sub("", q)
    q = _TRAILING_CHANNEL_WEB.sub("", q)
    q = re.sub(r"^(?:for|about)\s+", "", q, flags=re.I)
    q = re.sub(r"\s+", " ", q).strip()
    return q


def clean_reminder_title(title: str, *, segment: str = "") -> str:
    """Drop command words so Reminders store the task, not the instruction."""
    t = (title or "").strip()
    if not t and segment:
        t = segment.strip()
    lowered = t.lower()
    changed = True
    while changed and t:
        changed = False
        for prefix in _REMINDER_PREFIXES:
            if lowered.startswith(prefix):
                t = t[len(prefix) :].strip()
                lowered = t.lower()
                changed = True
                break
        m = _META_TITLE_RE.match(t)
        if m:
            t = t[m.end() :].strip()
            lowered = t.lower()
            changed = True
    t = re.sub(r"^(?:to|about)\s+", "", t, flags=re.I).strip()
    t = re.sub(r"\s+at\s+\d{1,2}(?::\d{2})?\s*(?:am|pm)?\s*$", "", t, flags=re.I).strip()
    return t


def extract_search_queries_from_text(text: str) -> List[str]:
    """Pull search subjects from free text (current or prior turns)."""
    out: List[str] = []
    seen: set[str] = set()
    for pat in _QUERY_EXTRACTORS:
        m = pat.search((text or "").strip())
        if not m:
            continue
        q = clean_search_query((m.group("q") or "").strip())
        if len(q) < 2:
            continue
        key = q.lower()
        if key in seen:
            continue
        seen.add(key)
        out.append(q)
    return out


def clean_note_body(body: str, *, segment: str = "") -> str:
    """Strip note-command phrasing; keep the content to store in Notes."""
    t = (body or "").strip()
    if not t and segment:
        t = segment.strip()
    lowered = t.lower()
    changed = True
    while changed and t:
        changed = False
        for prefix in _NOTE_PREFIXES:
            if lowered.startswith(prefix):
                t = t[len(prefix) :].strip()
                lowered = t.lower()
                changed = True
                break
    t = re.sub(r"^(?:to|about|saying)\s+", "", t, flags=re.I).strip()
    return t


def _subject_from_prior_turns(prior_turn_texts: Sequence[str]) -> Optional[str]:
    for text in reversed(prior_turn_texts):
        queries = extract_search_queries_from_text(text)
        if queries:
            return queries[-1]
        cleaned = clean_reminder_title(text, segment=text)
        if cleaned and cleaned.lower() != text.lower():
            return cleaned
    return None


def resolve_reminder_anaphora(
    title: str,
    *,
    prior_queries: Sequence[str],
    raw_text: str = "",
    prior_turn_texts: Sequence[str] = (),
) -> str:
    """
    Map "do this/that tomorrow" to a concrete title using earlier segments or prior turns.
    """
    t = (title or "").strip()
    if not t:
        return t
    needs_resolve = bool(_ANAPHORA_RE.match(t)) or re.search(r"\b(this|that|it)\b", t, re.I)
    if not needs_resolve:
        return t

    subjects = list(prior_queries)
    turn_subject = _subject_from_prior_turns(prior_turn_texts)
    if turn_subject:
        subjects.append(turn_subject)

    if subjects:
        subject = subjects[-1]
        rest = _ANAPHORA_RE.sub("", t).strip()
        rest = re.sub(r"^(?:this|that|it)\s+", "", rest, flags=re.I).strip()
        if rest:
            return f"{subject} — {rest}" if len(rest) < 80 else f"{subject}"
        return f"Follow up: {subject}"

    if raw_text:
        for q in extract_search_queries_from_text(raw_text):
            rest = _ANAPHORA_RE.sub("", t).strip()
            return f"{q} — {rest}" if rest else f"Follow up: {q}"

    return clean_reminder_title(t)


def prior_search_queries_from_tasks(tasks: Sequence[object]) -> List[str]:
    """Collect search queries from already-planned tasks (comprehension graph)."""
    out: List[str] = []
    for task in tasks:
        tool = getattr(task, "tool", None)
        args = getattr(task, "arguments", None) or {}
        if tool == "safari_search" and isinstance(args, dict):
            q = clean_search_query(str(args.get("query") or ""))
            if q:
                out.append(q)
    return out
