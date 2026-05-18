"""
FastAPI entrypoint — composes routers, CORS, and startup/shutdown hooks.

WHY lifespan: create data directories, SQLite tables, and long-lived clients
once per process instead of ad-hoc checks inside every request handler.
"""

from __future__ import annotations

import asyncio
import contextlib
import logging
import sys
from collections import defaultdict
from contextlib import asynccontextmanager
from datetime import datetime, timedelta

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import or_, select

from app.agents.orchestrator import OrchestratorAgent
from app.connectors.plugins.lifecycle import get_plugin_lifecycle
from app.core.config import get_settings
from app.core.logging_config import setup_logging
from app.db.session import SessionLocal, init_db
from app.events import types as event_types
from app.events.bus import EventBus
from app.events.holder import set_runtime_event_bus
from app.events.sse_format import bus_event_to_sse
from app.events.sse_hub import SseHub
from app.memory import init_persistent_clients
from app.middleware.request_id import REQUEST_ID_HEADER, AccessLogMiddleware, RequestIDMiddleware
from app.models.agent_schedule_model import AgentSchedule
from app.routers import (
    automation,
    chat,
    comprehension,
    session,
    connectors_execute,
    connectors_permissions,
    conversations,
    openhuman_bridge,
    context,
    diagnostics,
    events,
    files,
    home,
    local_data,
    memory,
    settings as settings_router,
    skills,
    voice,
    workflows,
)
from app.observation.frontmost import fetch_frontmost_app_name
from app.observation.log import log_event, observation_should_log, user_frontmost_app_toggle_on
from app.services import voice_service
from app.services.recent_events import RecentEventsBuffer
from app.workers.background import BackgroundQueue
from app.workflows.learning import WorkflowLearningEngine

_settings = get_settings()
setup_logging(json_logs=_settings.omniboard_log_json, level_name=_settings.omniboard_log_level)

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings_obj = get_settings()
    settings_obj.chroma_path_resolved.mkdir(parents=True, exist_ok=True)
    settings_obj.upload_dir_resolved.mkdir(parents=True, exist_ok=True)
    settings_obj.files_workspace_resolved.mkdir(parents=True, exist_ok=True)
    init_db()
    init_persistent_clients()
    voice_service.preload_model()
    from app.voice.tts import preload_tts

    preload_tts()

    recent = RecentEventsBuffer()
    workflow_engine = WorkflowLearningEngine()
    bus = EventBus()
    sse_hub = SseHub()
    orchestrator = OrchestratorAgent(bus)
    background = BackgroundQueue()
    plugin_lifecycle = get_plugin_lifecycle()
    plugin_lifecycle.startup()

    async def _sse_bridge(event_type: str, payload: dict) -> None:
        item = bus_event_to_sse(event_type, payload)
        if item:
            await sse_hub.broadcast(item)

    for et in event_types.ALL_EVENT_TYPES:

        async def _capture(_event_type: str, payload: dict, topic: str = et) -> None:
            recent.push(topic, payload)

        bus.subscribe(et, _capture)
        bus.subscribe(et, _sse_bridge)

    async def poll_schedules() -> None:
        st = get_settings()
        while True:
            try:
                await asyncio.sleep(max(5, int(st.omniboard_schedule_poll_sec)))
                db = SessionLocal()
                try:
                    now = datetime.utcnow()
                    rows = (
                        db.execute(
                            select(AgentSchedule).where(
                                AgentSchedule.enabled.is_(True),
                                or_(AgentSchedule.next_run_at.is_(None), AgentSchedule.next_run_at <= now),
                            )
                        )
                        .scalars()
                        .all()
                    )
                    for row in rows:
                        await bus.publish(
                            event_types.AGENT_MESSAGE,
                            {
                                "from": "scheduler",
                                "to": None,
                                "topic": "agent.schedule.tick",
                                "body": {"name": row.name, "payload": row.payload_json},
                            },
                        )
                        row.last_run_at = now
                        row.next_run_at = now + timedelta(seconds=max(30, int(row.interval_sec or 300)))
                    if rows:
                        db.commit()
                finally:
                    db.close()
            except asyncio.CancelledError:
                raise
            except Exception:  # noqa: BLE001
                logger.exception("schedule_poll_failed")

    sched_task = asyncio.create_task(poll_schedules(), name="agent_schedule_poll")

    async def poll_frontmost_app() -> None:
        st = get_settings()
        while True:
            try:
                await asyncio.sleep(max(30, int(st.omniboard_observation_frontmost_poll_sec)))
                if sys.platform != "darwin":
                    continue
                if not st.omniboard_observation_enabled:
                    continue
                db = SessionLocal()
                try:
                    if not observation_should_log(db):
                        continue
                    if not user_frontmost_app_toggle_on(db):
                        continue
                    name = fetch_frontmost_app_name()
                    if name:
                        log_event(db, "app_frontmost", {"app_name": name})
                finally:
                    db.close()
            except asyncio.CancelledError:
                raise
            except Exception:  # noqa: BLE001
                logger.exception("frontmost_poll_failed")

    frontmost_task = asyncio.create_task(poll_frontmost_app(), name="observation_frontmost_poll")

    set_runtime_event_bus(bus)

    app.state.bus = bus
    app.state.sse_hub = sse_hub
    app.state.orchestrator = orchestrator
    app.state.background = background
    app.state.plugin_lifecycle = plugin_lifecycle
    app.state.recent_events = recent
    app.state.workflow_engine = workflow_engine
    app.state.voice_live_sessions = defaultdict(list)
    app.state.voice_live_session_paths = {}

    yield

    sched_task.cancel()
    frontmost_task.cancel()
    with contextlib.suppress(Exception):
        await sched_task
    with contextlib.suppress(Exception):
        await frontmost_task
    plugin_lifecycle.shutdown()
    from app.services.http_client import close_http_client

    await close_http_client()


app = FastAPI(title="Omniboard Core API", version="0.1.0", lifespan=lifespan)

settings_cfg = get_settings()
if settings_cfg.omniboard_enable_access_log_middleware:
    app.add_middleware(AccessLogMiddleware)
if settings_cfg.omniboard_enable_request_id_middleware:
    app.add_middleware(RequestIDMiddleware, header_name=REQUEST_ID_HEADER)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings_cfg.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(chat.router)
app.include_router(comprehension.router)
app.include_router(session.router)
app.include_router(conversations.router)
app.include_router(voice.router)
app.include_router(home.router)
app.include_router(memory.router)
app.include_router(automation.router)
app.include_router(settings_router.router)
app.include_router(local_data.router)
app.include_router(files.router)
app.include_router(diagnostics.router)
app.include_router(context.router)
app.include_router(events.router)
app.include_router(skills.router)
app.include_router(workflows.router)
app.include_router(connectors_execute.router)
app.include_router(connectors_permissions.router)
app.include_router(openhuman_bridge.router)


@app.get("/health")
def health():
    """Tiny probe for dashboards and beginner debugging."""
    return {"status": "ok", "version": "0.1.0"}
