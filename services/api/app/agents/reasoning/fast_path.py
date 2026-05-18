"""Skip heavy memory / intent work for trivial user messages."""

from __future__ import annotations

import re

_GREETING = re.compile(
    r"^(hi|hey|hello|yo|sup|hiya|howdy|good\s+(morning|afternoon|evening)|"
    r"what'?s\s+up|thanks|thank\s+you|ok|okay|bye|goodbye)[\s!.?]*$",
    re.I,
)

_HEARING_CHECK = re.compile(
    r"^(hi|hey|hello)[^.!?]*\b(can you hear|hear me|are you there)\b",
    re.I,
)

_CONVERSATION_META = re.compile(
    r"\b(conversation|session)\b.*\b(active|on|going|still|open)\b"
    r"|\b(active|on|going)\b.*\b(conversation|session)\b"
    r"|\b(are we|is it|is the|still)\b.*\b(conversation|talking|listening|session)\b"
    r"|\bstill in\b.*\b(conversation|session)\b",
    re.I,
)

_ACTION = re.compile(
    r"\b(open|launch|start|run|quit|close|directions?|navigate)\b"
    r"|\b(calendar|schedule|agenda|reminder|contact|safari|search|look\s+up)\b"
    r"|\bwhat'?s on my\b",
    re.I,
)

FAST_SYSTEM = (
    "You are Omniboard, a friendly local assistant. "
    "Reply in one short sentence. No preamble."
)


def is_action_request(text: str) -> bool:
    return bool(_ACTION.search((text or "").strip()))


def is_trivial_message(text: str) -> bool:
    t = (text or "").strip()
    if not t:
        return False
    if _ACTION.search(t):
        return False
    if len(t) <= 24 and _GREETING.match(t):
        return True
    if len(t) <= 80 and _HEARING_CHECK.search(t):
        return True
    if len(t) <= 12 and t.count(" ") <= 2:
        return True
    return False


def meta_instant_reply(text: str) -> str | None:
    """Status questions about voice session / conversation mode — no LLM."""
    t = (text or "").strip()
    if not t or _ACTION.search(t):
        return None
    if not _CONVERSATION_META.search(t):
        return None
    return (
        "Yes — conversation mode is on. I keep listening after each reply until you tap "
        "the orb again to end the session, or say goodbye."
    )


def trivial_instant_reply(text: str) -> str | None:
    """
    Deterministic reply for greetings / mic checks — no Ollama round-trip.
    Avoids multi-minute hangs when the local model is cold or overloaded.
    """
    t = (text or "").strip()
    if not t or not is_trivial_message(t):
        return None
    if _HEARING_CHECK.search(t):
        return "Yes, I hear you clearly. Go ahead — what would you like?"
    if _GREETING.match(t):
        return "Hey! I'm here. What can I help with?"
    return "I'm listening. What would you like to do?"
