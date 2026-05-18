"""Fuzzy match app names against the automation allow-list."""

from __future__ import annotations

import difflib
import re
from typing import List, Optional

from app.core.config import get_settings
from app.core.tier_a import normalize_app_voice_name

_OPEN_RE = re.compile(
    r"(?:open|launch|start)\s+(?:the\s+)?(?P<app>[A-Za-z][A-Za-z0-9\s]{0,40})(?:\s+app)?(?=\s|$|[,.])",
    re.I,
)

# Trailing chat filler after the app name ("open Safari for me", "launch Notes please").
_APP_TAIL_RE = re.compile(
    r"\s+(?:for\s+me|please|thanks|thank\s+you|now|right\s+now)\s*$",
    re.I,
)


def extract_app_phrase(segment: str) -> Optional[str]:
    m = _OPEN_RE.search(segment or "")
    if not m:
        return None
    app = m.group("app").strip()
    app = _APP_TAIL_RE.sub("", app).strip()
    return app or None


def resolve_app_name(raw: str, *, allowed: Optional[List[str]] = None) -> tuple[Optional[str], float]:
    """
    Return (canonical_app_name, confidence). confidence 1.0 = exact match.
    """
    apps = allowed if allowed is not None else get_settings().allowed_app_ids
    if not apps:
        return None, 0.0
    name = normalize_app_voice_name(raw or "")
    if not name:
        return None, 0.0
    lower_map = {a.lower(): a for a in apps}
    if name.lower() in lower_map:
        return lower_map[name.lower()], 1.0
    matches = difflib.get_close_matches(name, apps, n=1, cutoff=0.72)
    if matches:
        ratio = difflib.SequenceMatcher(None, name.lower(), matches[0].lower()).ratio()
        return matches[0], max(0.75, ratio)
    return None, 0.0
