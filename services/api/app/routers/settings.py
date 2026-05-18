"""
SQLite-backed settings API.

WHY: durable preferences survive backend restarts; Chroma stays for semantic
memory while SQL stays for structured config the UI relies on.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.models.settings_model import Setting

router = APIRouter(prefix="/settings", tags=["settings"])


class SettingBody(BaseModel):
    key: str
    value: str


@router.get("/{key}")
def get_setting(key: str, db: Session = Depends(get_db)):
    row = db.get(Setting, key)
    if not row:
        raise HTTPException(status_code=404, detail="not found")
    return {"key": row.key, "value": row.value}


@router.post("")
def set_setting(body: SettingBody, db: Session = Depends(get_db)):
    row = db.get(Setting, body.key)
    if row:
        row.value = body.value
    else:
        db.add(Setting(key=body.key, value=body.value))
    db.commit()
    return {"ok": True}
