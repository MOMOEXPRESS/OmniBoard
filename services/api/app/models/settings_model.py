"""
Key/value settings persisted in SQLite.

WHY a generic KV table: v0.1 keeps schema tiny while still supporting arbitrary
preferences from the UI (theme, window position JSON, allowed_actions, etc.).
"""

from sqlalchemy import String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.session import Base


class Setting(Base):
    """Single table for app preferences — one row per key."""

    __tablename__ = "settings"

    key: Mapped[str] = mapped_column(String(256), primary_key=True)
    value: Mapped[str] = mapped_column(Text, nullable=False)
