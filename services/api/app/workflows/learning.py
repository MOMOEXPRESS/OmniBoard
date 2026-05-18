"""
Workflow learning — detects repeated anonymized action sequences.

Never auto-executes; surfaces `pending_suggestion` rows for optional UI toasts.
"""

from __future__ import annotations

import hashlib
import json
from collections import deque
from datetime import datetime, timedelta, timezone
from typing import Deque, Iterable, List

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.workflow_models import WorkflowPattern, WorkflowPendingSuggestion


class WorkflowLearningEngine:
    """Rolling buffer of recent step names persisted into `workflow_patterns`."""

    def __init__(self) -> None:
        self._buffer: Deque[str] = deque()

    def record_step(self, db: Session, step: str) -> None:
        settings = get_settings()
        max_steps = max(4, int(settings.omniboard_workflow_max_steps))
        self._buffer.append(step)
        while len(self._buffer) > max_steps:
            self._buffer.popleft()
        buf = list(self._buffer)
        max_suffix = min(6, len(buf))
        for size in range(2, max_suffix + 1):
            suffix = buf[-size:]
            self._upsert_pattern(db, suffix)

    def _upsert_pattern(self, db: Session, steps: List[str]) -> None:
        pattern_hash = hashlib.sha256(json.dumps(steps, separators=(",", ":")).encode("utf-8")).hexdigest()
        row = db.execute(select(WorkflowPattern).where(WorkflowPattern.pattern_hash == pattern_hash)).scalar_one_or_none()
        if row:
            row.occurrence_count = int(row.occurrence_count) + 1
            row.steps_json = steps
        else:
            db.add(WorkflowPattern(pattern_hash=pattern_hash, steps_json=steps, occurrence_count=1))
        db.commit()
        self._maybe_queue_suggestion(db, pattern_hash, steps)

    def _maybe_queue_suggestion(self, db: Session, pattern_hash: str, steps: List[str]) -> None:
        settings = get_settings()
        min_occ = max(2, int(settings.omniboard_workflow_min_occurrences))
        row = db.execute(select(WorkflowPattern).where(WorkflowPattern.pattern_hash == pattern_hash)).scalar_one_or_none()
        if not row or int(row.occurrence_count) != min_occ:
            return
        msg = f"Repeated sequence detected ({row.occurrence_count}×): {' → '.join(steps)}"
        existing = (
            db.execute(
                select(WorkflowPendingSuggestion)
                .where(
                    WorkflowPendingSuggestion.pattern_hash == pattern_hash,
                    WorkflowPendingSuggestion.dismissed.is_(False),
                )
                .limit(1)
            )
            .scalars()
            .first()
        )
        if existing:
            existing.message = msg
            existing.occurrence_count = int(row.occurrence_count)
            existing.steps_json = steps
        else:
            db.add(
                WorkflowPendingSuggestion(
                    pattern_hash=pattern_hash,
                    steps_json=steps,
                    occurrence_count=int(row.occurrence_count),
                    message=msg,
                    dismissed=False,
                )
            )
        db.commit()

    def suggestions(self, db: Session, *, limit: int = 5) -> List[dict]:
        rows = (
            db.execute(
                select(WorkflowPattern).order_by(WorkflowPattern.occurrence_count.desc()).limit(limit)
            )
            .scalars()
            .all()
        )
        return [
            {
                "pattern_hash": r.pattern_hash,
                "steps": r.steps_json,
                "occurrence_count": r.occurrence_count,
            }
            for r in rows
            if int(r.occurrence_count) >= get_settings().omniboard_workflow_min_occurrences
        ]

    def pending(self, db: Session) -> dict | None:
        row = (
            db.execute(
                select(WorkflowPendingSuggestion)
                .where(WorkflowPendingSuggestion.dismissed.is_(False))
                .order_by(WorkflowPendingSuggestion.id.desc())
                .limit(1)
            )
            .scalars()
            .first()
        )
        if not row:
            return None
        return {
            "pattern_hash": row.pattern_hash,
            "steps": row.steps_json,
            "occurrence_count": row.occurrence_count,
            "message": row.message,
            "created_at": row.created_at.isoformat() if row.created_at else None,
        }

    def dismiss_pending(self, db: Session, pattern_hash: str | None = None) -> None:
        stmt = select(WorkflowPendingSuggestion).where(WorkflowPendingSuggestion.dismissed.is_(False))
        if pattern_hash:
            stmt = stmt.where(WorkflowPendingSuggestion.pattern_hash == pattern_hash)
        rows = db.execute(stmt).scalars().all()
        for r in rows:
            r.dismissed = True
        db.commit()

    def prune_old_patterns(self, db: Session, *, ttl_days: int = 30) -> int:
        cutoff = datetime.now(timezone.utc) - timedelta(days=ttl_days)
        # SQLite stores naive UTC from server_default — compare naive
        rows = db.execute(select(WorkflowPattern)).scalars().all()
        deleted = 0
        for r in rows:
            if r.last_seen_at and r.last_seen_at.replace(tzinfo=None) < cutoff.replace(tzinfo=None):
                db.delete(r)
                deleted += 1
        if deleted:
            db.commit()
        return deleted


def record_observation_steps(db: Session, engine: WorkflowLearningEngine, steps: Iterable[str]) -> None:
    for s in steps:
        engine.record_step(db, s)
