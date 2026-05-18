"""Lightweight utterance cleanup before comprehension."""

from __future__ import annotations

import re

_FILLERS = re.compile(r"\b(uh+|um+|like|you know)\b", re.I)
_MULTISPACE = re.compile(r"\s+")
# Colloquial / ASR variants → patterns comprehension already understands.
_SEARCH_UP = re.compile(r"\bsearch\s+up\b", re.I)
_LOOK_SOMETHING_UP = re.compile(r"\blook\s+something\s+up\b", re.I)


def normalize_utterance(text: str) -> str:
    t = (text or "").strip()
    t = _SEARCH_UP.sub("search for", t)
    t = _LOOK_SOMETHING_UP.sub("look up", t)
    t = _FILLERS.sub(" ", t)
    t = _MULTISPACE.sub(" ", t).strip()
    return t
