"""Manual connector execution — primarily for diagnostics and future UI."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, Optional

from fastapi import APIRouter
from pydantic import BaseModel, Field

from app.connectors.plugins.lifecycle import get_plugin_lifecycle

router = APIRouter(prefix="/connectors", tags=["connectors"])


@router.get("/registry-manifest")
def registry_manifest() -> Dict[str, Any]:
    """Static manifest describing bundled connectors + mock scopes."""
    path = Path(__file__).resolve().parents[1] / "connectors" / "registry_manifest.json"
    return json.loads(path.read_text(encoding="utf-8"))


class ExecuteBody(BaseModel):
    connector_id: str = Field(min_length=1)
    action: str = Field(default="ping")
    args: Optional[Dict[str, Any]] = None


@router.post("/execute")
def execute_connector(body: ExecuteBody) -> Dict[str, Any]:
    return get_plugin_lifecycle().execute_connector(body.connector_id, body.action, body.args)
