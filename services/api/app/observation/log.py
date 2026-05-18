"""
Observation logging — local-only, synthetic events; no window titles or keystrokes.

macOS: real window/app focus tracking requires a future native helper with TCC
prompts. This module only persists explicitly tagged stub events.
"""

from __future__ import annotations

import asyncio
import json
import logging
from pathlib import Path
from typing import Any, Dict

from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.events import types as event_types
from app.events.holder import get_runtime_event_bus
from app.models.settings_model import Setting
from app.models.observation_event_model import ObservationEvent

logger = logging.getLogger(__name__)

SETTING_OBSERVATION_TOGGLE = "feature.observation"
SETTING_FRONTMOST_APP = "observation.frontmost_app"


def user_observation_toggle_on(db: Session) -> bool:
    row = db.get(Setting, SETTING_OBSERVATION_TOGGLE)
    return bool(row and row.value.strip().lower() in {"1", "true", "yes", "on"})


def user_frontmost_app_toggle_on(db: Session) -> bool:
    row = db.get(Setting, SETTING_FRONTMOST_APP)
    return bool(row and row.value.strip().lower() in {"1", "true", "yes", "on"})


def observation_should_log(db: Session) -> bool:
    settings = get_settings()
    if not settings.omniboard_observation_enabled:
        return False
    return user_observation_toggle_on(db)


def log_event(
    db: Session,
    event_type: str,
    payload: Dict[str, Any],
) -> None:
    if not observation_should_log(db):
        return
    safe_payload = {k: v for k, v in payload.items() if k != "raw"}  # defensive strip
    row = ObservationEvent(event_type=event_type, payload_json=safe_payload)
    db.add(row)
    db.commit()
    _maybe_append_jsonl(event_type, safe_payload)
    bus = get_runtime_event_bus()
    if bus is not None:
        try:
            loop = asyncio.get_running_loop()
        except RuntimeError:
            loop = None
        if loop is not None:

            async def _pub() -> None:
                try:
                    await bus.publish(
                        event_types.OBSERVATION_LOGGED,
                        {"event_type": event_type, "payload": safe_payload},
                    )
                except Exception:  # noqa: BLE001
                    logger.exception("observation_bus_publish_failed")

            loop.create_task(_pub())


def _maybe_append_jsonl(event_type: str, payload: Dict[str, Any]) -> None:
    settings = get_settings()
    path = str(settings.omniboard_observation_jsonl_path or "").strip()
    if not path:
        return
    try:
        p = Path(path)
        if not p.is_absolute():
            p = Path(__file__).resolve().parents[2] / p
        p.parent.mkdir(parents=True, exist_ok=True)
        line = json.dumps({"event_type": event_type, "payload": payload}, ensure_ascii=False)
        with p.open("a", encoding="utf-8") as f:
            f.write(line + "\n")
    except Exception:  # noqa: BLE001
        logger.exception("observation_jsonl_append_failed")


def stub_app_focus_event(db: Session) -> None:
    """Synthetic focus stub — documents intent without reading real windows."""
    log_event(
        db,
        "app_focus_stub",
        {"detail": "No OS window metadata captured in this build."},
    )
