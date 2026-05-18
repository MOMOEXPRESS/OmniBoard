"""
Assemble the stable system prompt from OpenHuman-adapted markdown files.

Marker `OMNIBOARD_REASONING_V1` lets the turn engine detect an existing system
prefix (KV-cache style: don't rebuild every turn).
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

PROMPT_MARKER = "OMNIBOARD_REASONING_V1"
_PROMPTS_DIR = Path(__file__).resolve().parent.parent / "prompts"


def _read(name: str) -> str:
    path = _PROMPTS_DIR / name
    if not path.is_file():
        return ""
    return path.read_text(encoding="utf-8").strip()


@lru_cache
def build_system_prompt() -> str:
    parts = [
        PROMPT_MARKER,
        _read("soul.md"),
        _read("identity.md"),
        _read("orchestrator.md"),
    ]
    return "\n\n---\n\n".join(p for p in parts if p)


def is_omniboard_system_message(content: str) -> bool:
    return content.strip().startswith(PROMPT_MARKER)
