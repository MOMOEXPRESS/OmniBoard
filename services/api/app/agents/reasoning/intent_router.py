"""
Lightweight intent hints (OpenHuman orchestrator decision tree, rule-based).

Does not call the LLM — adds a short planner note for ambiguous requests.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from enum import Enum
from typing import List, Optional


class IntentKind(str, Enum):
    DIRECT = "direct"
    MEMORY = "memory"
    AUTOMATION = "automation"
    RESEARCH = "research"


@dataclass
class IntentHint:
    kind: IntentKind
    note: str


_MEMORY_RE = re.compile(
    r"\b(remember|recall|last time|what did (we|i)|you said|earlier|before|"
    r"previous(ly)?|history|recap|remind me what)\b",
    re.I,
)
_AUTOMATION_RE = re.compile(
    r"\b(open|launch|start|run|quit|close)\b.+\b(app|application|safari|chrome|"
    r"calculator|terminal|finder|spotify)\b|\bopen\s+[A-Z][a-zA-Z]+\b",
    re.I,
)
_RESEARCH_RE = re.compile(
    r"\b(compare|analyze|analyse|pros and cons|trade.?off|deep dive|"
    r"step by step|architecture|design doc|write a (plan|outline|report))\b",
    re.I,
)
_GREETING_RE = re.compile(r"^(hi|hey|hello|yo|sup|good (morning|afternoon|evening))[\s!.?]*$", re.I)


def classify_intent(text: str) -> List[IntentHint]:
    t = (text or "").strip()
    if not t:
        return [IntentHint(IntentKind.DIRECT, "Empty message — ask what they need.")]
    hints: List[IntentHint] = []
    if _GREETING_RE.match(t):
        hints.append(IntentHint(IntentKind.DIRECT, "Greeting — reply briefly and warmly."))
    if _MEMORY_RE.search(t):
        hints.append(
            IntentHint(
                IntentKind.MEMORY,
                "Likely memory recall — prioritize Retrieved memory block; cite sources.",
            )
        )
    if _AUTOMATION_RE.search(t):
        hints.append(
            IntentHint(
                IntentKind.AUTOMATION,
                "Likely automation — confirm app/command is allow-listed; don't fake execution.",
            )
        )
    if _RESEARCH_RE.search(t):
        hints.append(
            IntentHint(
                IntentKind.RESEARCH,
                "Structured task — use clear sections; note no live web unless configured.",
            )
        )
    if not hints:
        hints.append(IntentHint(IntentKind.DIRECT, "Default — answer directly unless memory block helps."))
    return hints


def format_intent_block(text: str) -> str:
    hints = classify_intent(text)
    lines = ["[Intent hints]"] + [f"- {h.kind.value}: {h.note}" for h in hints]
    return "\n".join(lines)
