"""
Proxy and utilities for the vendored OpenHuman Rust core.

Omniboard API stays on :8765; OpenHuman core defaults to :7788/rpc when running.
"""

from __future__ import annotations

from typing import Any, Dict, Optional

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app.core.config import get_settings
from app.integrations.openhuman.client import OpenHumanClient, OpenHumanError
from app.integrations.openhuman.memory_chunk import chunk_markdown
from app.integrations.openhuman.tokenjuice import compact_for_llm

router = APIRouter(prefix="/integrations/openhuman", tags=["openhuman"])


def _client() -> OpenHumanClient:
    s = get_settings()
    return OpenHumanClient(
        s.omniboard_openhuman_rpc_url,
        token=s.omniboard_openhuman_rpc_token or None,
        timeout_sec=s.omniboard_openhuman_rpc_timeout_sec,
    )


class RpcCallBody(BaseModel):
    method: str = Field(..., min_length=1, description="OpenHuman JSON-RPC method name")
    params: Dict[str, Any] = Field(default_factory=dict)


class CompactBody(BaseModel):
    text: str
    max_chars: Optional[int] = 12_000


class ChunkBody(BaseModel):
    markdown: str
    max_chars: Optional[int] = 12_000
    source: Optional[str] = None


@router.get("/status")
async def openhuman_status():
    """Whether the OpenHuman sidecar is enabled and reachable."""
    s = get_settings()
    if not s.omniboard_openhuman_enabled:
        return {
            "enabled": False,
            "rpc_url": s.omniboard_openhuman_rpc_url,
            "vendored_path": "vendor/openhuman",
            "hint": "Set OMNIBOARD_OPENHUMAN_ENABLED=true and run scripts/openhuman-core-serve.sh",
        }
    probe = await _client().health_probe()
    return {"enabled": True, **probe}


@router.post("/rpc")
async def openhuman_rpc(body: RpcCallBody):
    """Pass-through JSON-RPC call to openhuman-core (power users / debugging)."""
    s = get_settings()
    if not s.omniboard_openhuman_enabled:
        raise HTTPException(503, "OpenHuman bridge disabled (OMNIBOARD_OPENHUMAN_ENABLED=false)")
    try:
        result = await _client().call(body.method, body.params)
    except OpenHumanError as exc:
        raise HTTPException(502, str(exc)) from exc
    return {"result": result}


@router.post("/compact")
async def compact_text(body: CompactBody):
    """TokenJuice-style compaction (Python subset; no Rust core required)."""
    return {"text": compact_for_llm(body.text, max_chars=body.max_chars)}


@router.post("/chunk")
async def chunk_text(body: ChunkBody):
    """Memory-tree-style markdown chunking (Python subset)."""
    chunks = chunk_markdown(
        body.markdown,
        max_chars=body.max_chars or 12_000,
        source=body.source,
    )
    return {
        "chunks": [
            {"index": c.index, "text": c.text, "source": c.source}
            for c in chunks
        ]
    }
