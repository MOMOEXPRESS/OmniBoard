"""
Semantic memory facade — keeps imports ergonomic for routers and agents.

WHY a package: beginners can navigate to `app/memory/` to learn persistence,
while implementation details stay in `app/services/memory_service.py`.
"""

from app.services.memory_service import add_memory, delete_memory, init_persistent_clients, peek_recent_memories, query_memory, clear_all_memories

__all__ = ["add_memory", "clear_all_memories", "delete_memory", "init_persistent_clients", "peek_recent_memories", "query_memory"]
