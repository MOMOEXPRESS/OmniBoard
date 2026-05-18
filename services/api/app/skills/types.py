"""Skill manifest types (agentskills.io-style subset)."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import List, Optional


@dataclass
class SkillRecord:
    name: str
    description: str
    source: str
    path: Path
    category: str = ""
    trust_tier: str = "unreviewed"
    enabled: bool = False
    required_capabilities: List[str] = field(default_factory=list)
