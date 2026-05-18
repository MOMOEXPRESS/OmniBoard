"""
Chroma-backed memory for conversations, preferences, and projects.

WHY direct chromadb: keeps behavior obvious while LangChain can wrap the same
data later (`app/services/langchain_pipeline.py`).
"""

from __future__ import annotations

import uuid
from typing import Any, Dict, List, Optional

import chromadb
from chromadb.api.models.Collection import Collection

from app.core.config import get_settings

_client: chromadb.PersistentClient | None = None


def init_persistent_clients() -> None:
    """
    Warm Chroma during FastAPI lifespan.

    WHY: fail fast on permissions/path issues instead of on first user request.
    """
    _ = _get_client()


def _get_client() -> chromadb.PersistentClient:
    global _client
    if _client is None:
        settings = get_settings()
        _client = chromadb.PersistentClient(path=str(settings.chroma_path_resolved))
    return _client


def _collection(name: str = "omniboard_memory") -> Collection:
    """Named collection — future versions may shard by user or workspace."""
    return _get_client().get_or_create_collection(
        name=name,
        metadata={"description": "Omniboard Core v0.1 memory"},
    )


def add_memory(
    *,
    text: str,
    kind: str,
    project: Optional[str] = None,
    metadata: Optional[Dict[str, Any]] = None,
) -> str:
    """Store a document chunk with metadata filters (`kind`, `project`)."""
    coll = _collection()
    doc_id = str(uuid.uuid4())
    meta: Dict[str, Any] = {"kind": kind}
    if project:
        meta["project"] = project
    if metadata:
        for k, v in metadata.items():
            meta[k] = v if isinstance(v, (str, int, float, bool)) else str(v)
    coll.add(ids=[doc_id], documents=[text], metadatas=[meta])
    return doc_id


def query_memory(
    *,
    query: str,
    kind: Optional[str] = None,
    project: Optional[str] = None,
    n_results: int = 5,
) -> List[Dict[str, Any]]:
    """Semantic search with optional metadata filters."""
    coll = _collection()
    where: Dict[str, Any] | None = None
    if kind and project:
        where = {"$and": [{"kind": kind}, {"project": project}]}
    elif kind:
        where = {"kind": kind}
    elif project:
        where = {"project": project}
    res = coll.query(query_texts=[query], n_results=n_results, where=where)
    out: List[Dict[str, Any]] = []
    ids = res.get("ids") or [[]]
    docs = res.get("documents") or [[]]
    metas = res.get("metadatas") or [[]]
    dists = res.get("distances") or [[]]
    for i, doc_id in enumerate(ids[0]):
        out.append(
            {
                "id": doc_id,
                "document": docs[0][i] if docs[0] else "",
                "metadata": metas[0][i] if metas[0] else {},
                "distance": dists[0][i] if dists and dists[0] else None,
            }
        )
    return out


def delete_memory(doc_id: str) -> None:
    """Remove a stored memory by id."""
    _collection().delete(ids=[doc_id])


def clear_all_memories() -> int:
    """Delete every document in the default collection — used for local wipe flows."""
    coll = _collection()
    data = coll.get(include=[])
    ids = data.get("ids") or []
    if ids:
        coll.delete(ids=ids)
    return len(ids)


def peek_recent_memories(*, limit: int = 20) -> list[dict[str, Any]]:
    """Return the most recently inserted rows (best-effort; Chroma insertion order)."""
    coll = _collection()
    take = max(1, min(limit, 50))
    data = coll.get(include=["documents", "metadatas"], limit=take)
    ids = data.get("ids") or []
    docs = data.get("documents") or []
    metas = data.get("metadatas") or []
    out: list[dict[str, Any]] = []
    for i, doc_id in enumerate(ids):
        out.append(
            {
                "id": doc_id,
                "document": docs[i] if i < len(docs) else "",
                "metadata": metas[i] if i < len(metas) else {},
            }
        )
    return list(reversed(out))
