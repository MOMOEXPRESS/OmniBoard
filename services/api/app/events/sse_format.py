"""Map bus events to overlay-friendly SSE payloads."""

from __future__ import annotations

from typing import Any, Dict, Optional

from app.events import types as event_types


def bus_event_to_sse(event_type: str, payload: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    if event_type == event_types.UI_STATUS:
        return {
            "event": "status",
            "message": payload.get("message") or "",
            "phase": payload.get("phase") or "working",
        }

    if event_type == event_types.UI_ACTION_CARD:
        return {
            "event": "card",
            "id": payload.get("id") or "",
            "kind": payload.get("kind") or "planned",
            "tool": payload.get("tool") or "",
            "title": payload.get("title") or "",
            "detail": payload.get("detail") or "",
            "ok": payload.get("ok"),
            "phase": payload.get("phase") or "working",
        }

    if event_type == event_types.CHAT_REQUESTED:
        return {"event": "status", "message": "Thinking…", "phase": "thinking"}

    if event_type == event_types.CHAT_COMPLETED:
        return {"event": "status", "message": "Done", "phase": "idle"}

    if event_type == event_types.VOICE_RECEIVED:
        return {"event": "status", "message": "Heard you — thinking…", "phase": "transcribing"}

    if event_type == event_types.AUTOMATION_INVOKED:
        kind = payload.get("kind") or "action"
        if kind == "launch":
            app = payload.get("app_id") or "app"
            return {"event": "status", "message": f"Opening {app}…", "phase": "working"}
        return {"event": "status", "message": "Running automation…", "phase": "working"}

    if event_type == event_types.AGENT_MESSAGE:
        body = payload.get("body") or {}
        if isinstance(body, dict) and body.get("status_line"):
            return {
                "event": "status",
                "message": str(body["status_line"]),
                "phase": body.get("phase") or "working",
            }
        topic = payload.get("topic") or ""
        if topic == "tool.start":
            return {
                "event": "status",
                "message": payload.get("message") or "Using a tool…",
                "phase": "working",
            }

    return None
