"""Recent bus events and live SSE stream for overlay captions."""

from __future__ import annotations

from typing import Any, Dict

from fastapi import APIRouter, Request
from fastapi.responses import StreamingResponse

router = APIRouter(prefix="/events", tags=["events"])


@router.get("/recent")
def recent_events(request: Request, limit: int = 20) -> Dict[str, Any]:
    buf = getattr(request.app.state, "recent_events", None)
    if buf is None:
        return {"items": []}
    items = buf.list_recent(limit=limit)
    return {"items": items}


@router.get("/stream")
async def events_stream(request: Request) -> StreamingResponse:
    """SSE — overlay subscribes for live status (`message`, `phase`)."""
    hub = getattr(request.app.state, "sse_hub", None)
    if hub is None:

        async def empty():
            yield "data: {\"event\":\"status\",\"message\":\"API starting…\",\"phase\":\"idle\"}\n\n"

        return StreamingResponse(empty(), media_type="text/event-stream")

    return StreamingResponse(
        hub.stream(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )
