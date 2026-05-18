"""Skills catalog and OpenClaw sync."""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field
from fastapi import APIRouter, HTTPException

from app.skills.manager import get_skill_manager

router = APIRouter(prefix="/skills", tags=["skills"])


class EnableBody(BaseModel):
    names: List[str] = Field(default_factory=list)
    enabled: bool = True


@router.get("")
def list_skills(
    source: Optional[str] = None,
    q: Optional[str] = None,
    limit: int = 80,
) -> Dict[str, Any]:
    mgr = get_skill_manager()
    rows = mgr.catalog(source=source, query=q, limit=limit)
    return {
        "items": [
            {
                "name": r.name,
                "description": r.description,
                "source": r.source,
                "category": r.category,
                "trust_tier": r.trust_tier,
                "enabled": r.enabled,
                "required_capabilities": r.required_capabilities,
            }
            for r in rows
        ],
        "stats": mgr.stats(),
    }


@router.post("/sync/openclaw")
def sync_openclaw() -> Dict[str, Any]:
    mgr = get_skill_manager()
    try:
        path = mgr.sync_openclaw_index()
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(
            status_code=500,
            detail={"code": "openclaw_sync_failed", "message": str(exc)},
        ) from exc
    return {"ok": True, "cache_path": str(path), "stats": mgr.stats()}


@router.post("/enable")
def enable_skills(body: EnableBody) -> Dict[str, Any]:
    mgr = get_skill_manager()
    mgr.set_enabled(body.names, body.enabled)
    return {"ok": True, "stats": mgr.stats()}
