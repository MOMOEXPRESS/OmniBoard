"""OpenClaw skills index — git sync from https://github.com/openclaw/skills."""

from __future__ import annotations

import json
import logging
import re
import subprocess
from pathlib import Path
from typing import List, Tuple

from app.skills.types import SkillRecord

logger = logging.getLogger(__name__)

OPENCLAW_REPO = "https://github.com/openclaw/skills.git"


def default_cache_root() -> Path:
    return Path.home() / ".omniboard" / "skill-cache" / "openclaw"


def sync_openclaw(cache_root: Path | None = None) -> Path:
    root = (cache_root or default_cache_root()).expanduser()
    if root.exists() and (root / ".git").exists():
        subprocess.run(
            ["git", "-C", str(root), "pull", "--ff-only"],
            check=True,
            capture_output=True,
            text=True,
        )
    else:
        root.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run(
            ["git", "clone", "--depth", "1", OPENCLAW_REPO, str(root)],
            check=True,
            capture_output=True,
            text=True,
        )
    return root


def _read_skill_md(skill_md: Path) -> Tuple[str, str]:
    text = skill_md.read_text(encoding="utf-8", errors="replace")
    name = skill_md.parent.name
    description = ""
    if text.startswith("---"):
        end = text.find("---", 3)
        if end > 0:
            front = text[3:end]
            for line in front.splitlines():
                if line.lower().startswith("name:"):
                    name = line.split(":", 1)[1].strip().strip('"')
                elif line.lower().startswith("description:"):
                    description = line.split(":", 1)[1].strip().strip('"')
    if not description:
        body = text.split("---", 2)[-1] if text.startswith("---") else text
        first = next((ln.strip() for ln in body.splitlines() if ln.strip()), "")
        description = first[:240]
    return name, description


def list_openclaw_skills(cache_root: Path | None = None, *, limit: int = 500) -> List[SkillRecord]:
    root = (cache_root or default_cache_root()).expanduser()
    skills_root = root / "skills"
    if not skills_root.is_dir():
        return []

    out: List[SkillRecord] = []
    for owner_dir in sorted(skills_root.iterdir()):
        if not owner_dir.is_dir():
            continue
        for skill_dir in sorted(owner_dir.iterdir()):
            if not skill_dir.is_dir():
                continue
            skill_md = skill_dir / "SKILL.md"
            if not skill_md.is_file():
                continue
            name, description = _read_skill_md(skill_md)
            sidecar = skill_dir / "_meta.json"
            caps: list[str] = []
            if sidecar.is_file():
                try:
                    meta = json.loads(sidecar.read_text(encoding="utf-8"))
                    caps = list(meta.get("required_capabilities") or [])
                except json.JSONDecodeError:
                    pass
            out.append(
                SkillRecord(
                    name=name,
                    description=description,
                    source="openclaw",
                    path=skill_dir,
                    category=owner_dir.name,
                    trust_tier="unreviewed",
                    enabled=False,
                    required_capabilities=caps,
                )
            )
            if len(out) >= limit:
                return out
    return out


def search_openclaw(query: str, cache_root: Path | None = None, *, limit: int = 40) -> List[SkillRecord]:
    q = query.strip().lower()
    if not q:
        return list_openclaw_skills(cache_root, limit=limit)
    pat = re.compile(re.escape(q))
    hits = []
    for rec in list_openclaw_skills(cache_root, limit=50_000):
        blob = f"{rec.name} {rec.description} {rec.category}".lower()
        if pat.search(blob):
            hits.append(rec)
        if len(hits) >= limit:
            break
    return hits
