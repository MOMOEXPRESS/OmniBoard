"""Per-connector execution permission for integration plugins."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import Boolean, DateTime, String, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db.session import Base


class ConnectorPermission(Base):
    """When allow_execute is false, lifecycle must block mock/real execute calls."""

    __tablename__ = "connector_permissions"

    connector_id: Mapped[str] = mapped_column(String(128), primary_key=True)
    allow_execute: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=False), server_default=func.now(), onupdate=func.now())
