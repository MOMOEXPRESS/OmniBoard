"""
Memory CRUD-ish API backed by Chroma.

WHY separate from chat: lets the UI save snippets explicitly and query them
without mixing persistence into the streaming chat path.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field

from app.agents.deps import get_bus
from app.events import types as event_types
from app.events.bus import EventBus
from app.memory import add_memory as persist_memory
from app.memory import delete_memory as remove_memory
from app.memory import peek_recent_memories, query_memory as search_memory

router = APIRouter(prefix="/memory", tags=["memory"])


class MemoryAdd(BaseModel):
    text: str
    kind: str = Field(default="conversation")
    project: Optional[str] = None
    metadata: Optional[Dict[str, Any]] = None


class MemoryQuery(BaseModel):
    query: str
    kind: Optional[str] = None
    project: Optional[str] = None
    n_results: int = 5


class MemoryDelete(BaseModel):
    id: str


@router.get("/recent")
def recent(limit: int = Query(default=12, ge=1, le=50)) -> list[dict[str, Any]]:
    """Return the latest stored snippets for Settings visualization."""
    return peek_recent_memories(limit=limit)


@router.post("/add")
async def add(body: MemoryAdd, bus: EventBus = Depends(get_bus)):
    doc_id = persist_memory(
        text=body.text,
        kind=body.kind,
        project=body.project,
        metadata=body.metadata,
    )
    await bus.publish(event_types.MEMORY_UPDATED, {"action": "add", "id": doc_id})
    return {"id": doc_id}


@router.post("/query")
def query(body: MemoryQuery) -> List[Dict[str, Any]]:
    return search_memory(
        query=body.query,
        kind=body.kind,
        project=body.project,
        n_results=body.n_results,
    )


@router.post("/delete")
async def delete(body: MemoryDelete, bus: EventBus = Depends(get_bus)):
    remove_memory(body.id)
    await bus.publish(event_types.MEMORY_UPDATED, {"action": "delete", "id": body.id})
    return {"ok": True}
