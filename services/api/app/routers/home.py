"""Home glance — date, weather, headlines for the voice-first board."""

from __future__ import annotations

from typing import Any, Dict

from fastapi import APIRouter

from app.services.live_glance import build_glance_payload

router = APIRouter(prefix="/home", tags=["home"])


@router.get("/glance")
async def home_glance() -> Dict[str, Any]:
    return await build_glance_payload()
