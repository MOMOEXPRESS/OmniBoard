"""Lightweight utterance cleanup before comprehension."""

from __future__ import annotations

import re

_FILLERS = re.compile(r"\b(uh+|um+|like|you know|please)\b", re.I)
_MULTISPACE = re.compile(r"\s+")


def normalize_utterance(text: str) -> str:
    t = (text or "").strip()
    t = _FILLERS.sub(" ", t)
    t = _MULTISPACE.sub(" ", t).strip()
    return t
