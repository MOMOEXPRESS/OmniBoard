"""Skill catalog — bundled paths + OpenClaw sync."""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import List, Optional

from app.skills.openclaw import default_cache_root, list_openclaw_skills, sync_openclaw
from app.skills.types import SkillRecord

logger = logging.getLogger(__name__)


class SkillManager:
    def __init__(self) -> None:
        self._settings_path = Path.home() / ".omniboard" / "skills_enabled.json"
        self._enabled: set[str] = self._load_enabled()

    def _load_enabled(self) -> set[str]:
        if not self._settings_path.is_file():
            return set()
        try:
            data = json.loads(self._settings_path.read_text(encoding="utf-8"))
            return set(data.get("enabled") or [])
        except (json.JSONDecodeError, OSError):
            return set()

    def _save_enabled(self) -> None:
        self._settings_path.parent.mkdir(parents=True, exist_ok=True)
        self._settings_path.write_text(
            json.dumps({"enabled": sorted(self._enabled)}, indent=2),
            encoding="utf-8",
        )

    def sync_openclaw_index(self) -> Path:
        root = sync_openclaw()
        logger.info("openclaw_sync_ok path=%s", root)
        return root

    def catalog(
        self,
        *,
        source: Optional[str] = None,
        query: Optional[str] = None,
        limit: int = 100,
    ) -> List[SkillRecord]:
        items: List[SkillRecord] = []
        if source in (None, "openclaw"):
            for rec in list_openclaw_skills(limit=min(limit, 500)):
                rec.enabled = rec.name in self._enabled
                if query:
                    q = query.lower()
                    blob = f"{rec.name} {rec.description}".lower()
                    if q not in blob:
                        continue
                items.append(rec)
                if len(items) >= limit:
                    break
        return items

    def set_enabled(self, names: List[str], enabled: bool) -> None:
        for n in names:
            if enabled:
                self._enabled.add(n)
            else:
                self._enabled.discard(n)
        self._save_enabled()

    def stats(self) -> dict:
        cache = default_cache_root()
        count = len(list_openclaw_skills(limit=100_000))
        return {
            "openclaw_cache": str(cache),
            "openclaw_synced": cache.is_dir() and (cache / ".git").exists(),
            "openclaw_skill_count": count,
            "enabled_count": len(self._enabled),
        }


def get_skill_manager() -> SkillManager:
    return SkillManager()
