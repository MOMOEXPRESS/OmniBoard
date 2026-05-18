"""
Filesystem helpers constrained to `OMNIBOARD_FILES_WORKSPACE`.

WHY: gives the assistant a narrow, auditable surface for local file hygiene
without exposing arbitrary disk access.
"""

from __future__ import annotations

from typing import List, Optional

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app.services import files_service

router = APIRouter(prefix="/files", tags=["files"])


class SearchBody(BaseModel):
    subpath: Optional[str] = Field(default=None, description="Relative folder under workspace")
    pattern: str = Field(..., description="Case-insensitive filename substring")
    max_results: int = 200


class OrganizeBody(BaseModel):
    subpath: Optional[str] = None
    dry_run: bool = True


@router.post("/search")
def search(body: SearchBody) -> dict:
    try:
        matches: List[str] = files_service.search_files(
            subpath=body.subpath,
            pattern=body.pattern,
            max_results=body.max_results,
        )
        return {"matches": matches, "count": len(matches)}
    except files_service.FilesServiceError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/organize")
def organize(body: OrganizeBody) -> dict:
    try:
        preview = files_service.organize_by_extension(subpath=body.subpath, dry_run=body.dry_run)
        return {"dry_run": body.dry_run, "moves": preview.moves, "count": len(preview.moves)}
    except files_service.FilesServiceError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
