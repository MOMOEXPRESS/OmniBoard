"""FastAPI helpers for accessing orchestrator/event bus from `Request.app.state`."""

from __future__ import annotations

from fastapi import Request

from app.agents.orchestrator import OrchestratorAgent
from app.events.bus import EventBus
from app.workers.background import BackgroundQueue


def get_bus(request: Request) -> EventBus:
    return request.app.state.bus


def get_orchestrator(request: Request) -> OrchestratorAgent:
    return request.app.state.orchestrator


def get_background_queue(request: Request) -> BackgroundQueue:
    return request.app.state.background
