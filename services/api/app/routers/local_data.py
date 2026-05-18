"""Local-first GDPR-style helpers — export or wipe user-owned rows and Chroma."""

from __future__ import annotations

import io
import json
import logging
import zipfile
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from sqlalchemy import delete
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.db.session import engine, get_db
from app.models.connector_permission_model import ConnectorPermission
from app.models.context_models import ProjectContext, UserPreference
from app.models.observation_event_model import ObservationEvent
from app.models.workflow_models import WorkflowPattern, WorkflowPendingSuggestion
from app.services import memory_service

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/settings/local-data", tags=["local-data"])


def _sqlite_file_path() -> Path | None:
    url = engine.url
    if not url.database:
        return None
    return Path(url.database)


class DeleteLocalBody(BaseModel):
    confirm: str = Field(min_length=1)
    full: bool = Field(default=False, description="If true, also clears SQLite settings rows.")


@router.get("/export")
def export_local_zip() -> StreamingResponse:
    """Zip SQLite DB + Chroma directory for offline backup."""
    settings = get_settings()
    buf = io.BytesIO()
    manifest: dict[str, Any] = {"paths": [], "version": "0.1"}
    with zipfile.ZipFile(buf, mode="w", compression=zipfile.ZIP_DEFLATED) as zf:
        db_path = _sqlite_file_path()
        if db_path and db_path.is_file():
            arc = "sqlite/omniboard.db"
            zf.write(db_path, arcname=arc)
            manifest["paths"].append(arc)
        chroma_root = settings.chroma_path_resolved
        if chroma_root.is_dir():
            for file_path in chroma_root.rglob("*"):
                if file_path.is_file():
                    rel = file_path.relative_to(chroma_root)
                    arc = f"chroma/{rel.as_posix()}"
                    zf.write(file_path, arcname=arc)
                    manifest["paths"].append(arc)
        zf.writestr("manifest.json", json.dumps(manifest, indent=2))
    buf.seek(0)
    headers = {"Content-Disposition": 'attachment; filename="omniboard-local-export.zip"'}
    logger.info("local_data_export", extra={"event": "local_data_export", "bytes": buf.getbuffer().nbytes})
    return StreamingResponse(buf, media_type="application/zip", headers=headers)


@router.post("/delete")
def delete_local_data(body: DeleteLocalBody, db: Session = Depends(get_db)) -> dict[str, Any]:
    if body.confirm.strip() != "DELETE_LOCAL_DATA":
        raise HTTPException(status_code=400, detail={"code": "confirm_required", "message": "Send confirm=DELETE_LOCAL_DATA"})
    cleared_mem = memory_service.clear_all_memories()
    deleted = {
        "memories_chroma_docs": cleared_mem,
        "observation_events": int(db.execute(delete(ObservationEvent)).rowcount or 0),
        "workflow_patterns": int(db.execute(delete(WorkflowPattern)).rowcount or 0),
        "workflow_pending": int(db.execute(delete(WorkflowPendingSuggestion)).rowcount or 0),
        "user_preferences": int(db.execute(delete(UserPreference)).rowcount or 0),
        "project_contexts": int(db.execute(delete(ProjectContext)).rowcount or 0),
        "connector_permissions": int(db.execute(delete(ConnectorPermission)).rowcount or 0),
    }
    if body.full:
        from app.models.settings_model import Setting

        deleted["settings_rows"] = int(db.execute(delete(Setting)).rowcount or 0)
    db.commit()
    logger.warning(
        "local_data_wipe",
        extra={"event": "local_data_wipe", "deleted": deleted, "full": body.full},
    )
    return {"ok": True, "deleted": deleted}
