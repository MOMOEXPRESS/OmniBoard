"""Connector execution permissions — SQLite-backed gate for mock/real plugins."""

from __future__ import annotations

from typing import List

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.models.connector_permission_model import ConnectorPermission

router = APIRouter(prefix="/connectors/permissions", tags=["connectors"])


class PermissionBody(BaseModel):
    connector_id: str = Field(min_length=1, max_length=128)
    allow_execute: bool = False


@router.get("")
def list_permissions(db: Session = Depends(get_db)) -> List[dict]:
    rows = db.execute(select(ConnectorPermission)).scalars().all()
    return [
        {
            "connector_id": r.connector_id,
            "allow_execute": bool(r.allow_execute),
            "updated_at": r.updated_at.isoformat() if r.updated_at else None,
        }
        for r in rows
    ]


@router.post("")
def upsert_permission(body: PermissionBody, db: Session = Depends(get_db)) -> dict:
    row = db.get(ConnectorPermission, body.connector_id)
    if row:
        row.allow_execute = body.allow_execute
    else:
        db.add(ConnectorPermission(connector_id=body.connector_id, allow_execute=body.allow_execute))
    db.commit()
    return {"ok": True}


@router.delete("/{connector_id}")
def delete_permission(connector_id: str, db: Session = Depends(get_db)) -> dict:
    row = db.get(ConnectorPermission, connector_id)
    if not row:
        raise HTTPException(status_code=404, detail={"code": "not_found", "message": "permission missing"})
    db.delete(row)
    db.commit()
    return {"ok": True}
