"""Workflow pattern learning — aggregates anonymized action sequences."""

from __future__ import annotations

from datetime import datetime

from typing import Any, List

from sqlalchemy import DateTime, Integer, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.types import JSON

from app.db.session import Base


class WorkflowPattern(Base):
    """Fingerprinted sequence of action types with occurrence counts."""

    __tablename__ = "workflow_patterns"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    pattern_hash: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    steps_json: Mapped[List[Any]] = mapped_column(JSON, nullable=False)
    occurrence_count: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    last_seen_at: Mapped[datetime] = mapped_column(DateTime(timezone=False), server_default=func.now(), onupdate=func.now())


class WorkflowPendingSuggestion(Base):
    """Latest suggestion for UI polling — never auto-executes."""

    __tablename__ = "workflow_pending_suggestions"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    pattern_hash: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    steps_json: Mapped[List[Any]] = mapped_column(JSON, nullable=False)
    occurrence_count: Mapped[int] = mapped_column(Integer, nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=False), server_default=func.now())
    dismissed: Mapped[bool] = mapped_column(default=False, nullable=False)
