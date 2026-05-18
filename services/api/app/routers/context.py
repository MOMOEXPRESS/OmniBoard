"""Personal context API — SQLite source of truth with optional Chroma mirroring."""

from __future__ import annotations

from typing import List

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.models.context_models import ProjectContext, UserPreference
from app.services import memory_service

router = APIRouter(prefix="/context", tags=["context"])


class UserPrefBody(BaseModel):
    key: str = Field(min_length=1, max_length=256)
    value: dict | list | str | int | float | bool | None


class ProjectCtxBody(BaseModel):
    project_key: str = Field(min_length=1, max_length=256)
    key: str = Field(min_length=1, max_length=256)
    value: dict | list | str | int | float | bool | None


@router.get("/preferences")
def list_preferences(db: Session = Depends(get_db)) -> List[dict]:
    rows = db.execute(select(UserPreference)).scalars().all()
    return [{"key": r.key, "value": r.value_json, "updated_at": r.updated_at.isoformat() if r.updated_at else None} for r in rows]


@router.post("/preferences")
def upsert_preference(body: UserPrefBody, db: Session = Depends(get_db)) -> dict:
    row = db.execute(select(UserPreference).where(UserPreference.key == body.key)).scalar_one_or_none()
    if row:
        row.value_json = body.value
    else:
        db.add(UserPreference(key=body.key, value_json=body.value))
    db.commit()
    text = f"preference:{body.key}={body.value}"
    memory_service.add_memory(text=text, kind="preference", metadata={"source": "user_preferences", "key": body.key})
    return {"ok": True}


@router.get("/projects/{project_key}")
def list_project_context(project_key: str, db: Session = Depends(get_db)) -> List[dict]:
    rows = db.execute(select(ProjectContext).where(ProjectContext.project_key == project_key)).scalars().all()
    return [
        {"project_key": r.project_key, "key": r.key, "value": r.value_json, "updated_at": r.updated_at.isoformat() if r.updated_at else None}
        for r in rows
    ]


@router.post("/projects")
def upsert_project_context(body: ProjectCtxBody, db: Session = Depends(get_db)) -> dict:
    row = (
        db.execute(
            select(ProjectContext).where(
                ProjectContext.project_key == body.project_key,
                ProjectContext.key == body.key,
            )
        )
        .scalar_one_or_none()
    )
    if row:
        row.value_json = body.value
    else:
        db.add(ProjectContext(project_key=body.project_key, key=body.key, value_json=body.value))
    db.commit()
    text = f"project:{body.project_key}:{body.key}={body.value}"
    memory_service.add_memory(
        text=text,
        kind="project_context",
        project=body.project_key,
        metadata={"source": "project_contexts", "key": body.key},
    )
    return {"ok": True}


@router.delete("/preferences/{key}")
def delete_preference(key: str, db: Session = Depends(get_db)) -> dict:
    row = db.execute(select(UserPreference).where(UserPreference.key == key)).scalar_one_or_none()
    if not row:
        raise HTTPException(status_code=404, detail={"code": "not_found", "message": "preference missing"})
    db.delete(row)
    db.commit()
    return {"ok": True}


@router.delete("/projects/{project_key}/{key}")
def delete_project_ctx(project_key: str, key: str, db: Session = Depends(get_db)) -> dict:
    row = (
        db.execute(
            select(ProjectContext).where(
                ProjectContext.project_key == project_key,
                ProjectContext.key == key,
            )
        )
        .scalar_one_or_none()
    )
    if not row:
        raise HTTPException(status_code=404, detail={"code": "not_found", "message": "project context missing"})
    db.delete(row)
    db.commit()
    return {"ok": True}
