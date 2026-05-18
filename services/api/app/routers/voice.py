"""
Voice transcription endpoint (multipart upload).
"""

from __future__ import annotations

import asyncio
import logging
import shutil
import uuid
from pathlib import Path

from fastapi import APIRouter, BackgroundTasks, Depends, File, Form, HTTPException, Query, Request, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.agents.deps import get_bus
from app.core.config import get_settings
from app.db.session import get_db
from app.events import types as event_types
from app.events.bus import EventBus
from app.events.ui_emit import emit_ui_status
from app.observation.log import log_event
from app.services import voice_service
from app.services.voice_session_cleanup import sweep_voice_live_sessions
from app.voice.interfaces import ModularWakePlaceholder
from app.voice.tts import get_tts_backend

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/voice", tags=["voice"])

_wake_placeholder = ModularWakePlaceholder()

MIN_LIVE_BYTES = 800


def _session_paths(request: Request) -> dict[str, Path]:
    store = getattr(request.app.state, "voice_live_session_paths", None)
    if store is None:
        store = {}
        request.app.state.voice_live_session_paths = store
    return store


def _sweep_live_paths(request: Request) -> None:
    paths = _session_paths(request)
    sweep_voice_live_sessions(paths)


@router.post("/transcribe")
async def transcribe(
    request: Request,
    audio: UploadFile = File(...),
    bus: EventBus = Depends(get_bus),
    db: Session = Depends(get_db),
):
    if not audio.filename:
        raise HTTPException(status_code=400, detail={"code": "bad_request", "message": "missing filename"})
    settings = get_settings()
    dest = settings.upload_dir_resolved / f"{uuid.uuid4()}_{audio.filename}"
    workflow = getattr(request.app.state, "workflow_engine", None)
    _sweep_live_paths(request)
    try:
        await emit_ui_status(bus, "Transcribing…", phase="transcribing")
        raw = await audio.read()

        def _transcribe_upload() -> tuple[str, str | None]:
            dest.write_bytes(raw)
            return voice_service.transcribe_file(dest)

        text, lang = await asyncio.to_thread(_transcribe_upload)
        await bus.publish(event_types.VOICE_RECEIVED, {"chars": len(text)})
        log_event(db, "voice_session", {"phase": "upload", "chars": len(text), "language": lang})
        if workflow is not None:
            try:
                workflow.record_step(db, "voice_session")
            except Exception:  # noqa: BLE001
                pass
        return {"text": text, "language": lang}
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=500, detail={"code": "voice_error", "message": str(exc)}) from exc
    finally:
        try:
            dest.unlink(missing_ok=True)
        except Exception:
            pass


@router.post("/live-chunk")
async def live_chunk(
    request: Request,
    session_id: str = Form(...),
    chunk_index: int = Form(0),
    audio: UploadFile = File(...),
    bus: EventBus = Depends(get_bus),
    db: Session = Depends(get_db),
):
    """
    Legacy / experimental: VoiceBar live slices only.

    **Conversation orb must not use this** — each call re-runs Whisper on the full
    growing file (~5–10s). Orb uses a single POST /voice/transcribe after silence.
    """
    if not session_id.strip():
        raise HTTPException(status_code=400, detail={"code": "bad_request", "message": "session_id required"})
    settings = get_settings()
    paths = _session_paths(request)
    sweep_voice_live_sessions(paths)
    dest = paths.get(session_id)
    if dest is None:
        dest = settings.upload_dir_resolved / f"live_{session_id}.webm"
        paths[session_id] = dest

    workflow = getattr(request.app.state, "workflow_engine", None)
    try:
        raw = await audio.read()

        def _transcribe_live() -> tuple[str, str | None, int]:
            dest.write_bytes(raw)
            size = dest.stat().st_size
            if size < MIN_LIVE_BYTES:
                return "", None, size
            text, lang = voice_service.transcribe_file(dest)
            return text, lang, size

        text, lang, size = await asyncio.to_thread(_transcribe_live)
        if size < MIN_LIVE_BYTES:
            return {
                "piece": "",
                "full_text": "",
                "language": None,
                "chunk_index": chunk_index,
                "wake_placeholder": {"activated": False, "reason": "too_small"},
            }
        await bus.publish(
            event_types.VOICE_RECEIVED,
            {"chars": len(text), "session_id": session_id, "chunk": chunk_index},
        )
        wake_ok, wake_reason = _wake_placeholder.evaluate(text, size)
        if chunk_index == 0:
            log_event(db, "voice_session", {"phase": "live_start", "session_id": session_id})
            if workflow is not None:
                try:
                    workflow.record_step(db, "voice_session")
                except Exception:  # noqa: BLE001
                    pass
        return {
            "piece": text,
            "full_text": text,
            "language": lang,
            "chunk_index": chunk_index,
            "wake_placeholder": {"activated": wake_ok, "reason": wake_reason},
        }
    except Exception as exc:  # noqa: BLE001
        logger.exception("live_chunk_failed session=%s", session_id)
        raise HTTPException(status_code=500, detail={"code": "voice_error", "message": str(exc)}) from exc


@router.post("/live-session/reset")
async def reset_live_session(request: Request, session_id: str = Query(...)) -> dict:
    paths = _session_paths(request)
    path = paths.pop(session_id, None)
    if path and path.exists():
        try:
            path.unlink(missing_ok=True)
        except Exception:
            pass
    legacy = getattr(request.app.state, "voice_live_sessions", None)
    if isinstance(legacy, dict):
        legacy.pop(session_id, None)
    return {"ok": True}


class WakeCheckBody(BaseModel):
    transcript: str = Field(default="", max_length=8000)
    chunk_bytes: int = Field(default=0, ge=0, le=50_000_000)


class SpeakBody(BaseModel):
    text: str = Field(min_length=1, max_length=4000)
    voice: str | None = Field(default=None, max_length=64)


@router.post("/speak")
def speak(body: SpeakBody, background_tasks: BackgroundTasks):
    backend = get_tts_backend()
    try:
        path = backend.synthesize(body.text, voice=body.voice)
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail={"code": "tts_unavailable", "message": str(exc)}) from exc
    media = "audio/wav" if str(path).endswith(".wav") else "audio/aiff"

    def _unlink_audio() -> None:
        try:
            path.unlink(missing_ok=True)
        except OSError:
            pass

    background_tasks.add_task(_unlink_audio)
    return FileResponse(path, media_type=media, filename=path.name)


@router.post("/wake-check")
def wake_check(body: WakeCheckBody) -> dict:
    ok, reason = _wake_placeholder.evaluate(body.transcript, int(body.chunk_bytes))
    return {"activated": ok, "reason": reason}


@router.get("/wake-config")
def wake_config() -> dict:
    """Desktop reads wake phrase, engine mode, and Porcupine keyword hints."""
    settings = get_settings()
    phrase = (settings.omniboard_wake_word_phrase or "wake up").strip().lower()
    engine = (settings.omniboard_wake_engine or "auto").strip().lower()
    if engine not in ("auto", "porcupine", "legacy"):
        engine = "auto"
    porcupine_key = (settings.omniboard_porcupine_keyword or "jarvis").strip().lower()
    return {
        "enabled": settings.omniboard_wake_word_enabled,
        "phrase": phrase,
        "continuous": settings.omniboard_voice_continuous,
        "engine": engine,
        "porcupine_keyword": porcupine_key,
        "aliases": ["wake up", "wakeup", "hey wake up", "omniboard", "omni board", "on board"],
        "porcupine_builtin_keywords": [
            "alexa",
            "americano",
            "blueberry",
            "bumblebee",
            "computer",
            "grapefruit",
            "grasshopper",
            "hey google",
            "hey siri",
            "jarvis",
            "ok google",
            "picovoice",
            "porcupine",
            "terminator",
        ],
    }
