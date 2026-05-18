"""TTL cleanup for legacy live-chunk session files on disk."""

from __future__ import annotations

import logging
import time
from pathlib import Path

logger = logging.getLogger(__name__)

LIVE_SESSION_TTL_SEC = 3600
MAX_LIVE_SESSION_ENTRIES = 32


def sweep_voice_live_sessions(
    paths: dict[str, Path],
    *,
    ttl_sec: int = LIVE_SESSION_TTL_SEC,
    max_entries: int = MAX_LIVE_SESSION_ENTRIES,
) -> int:
    """Remove stale live_*.webm files and dict entries. Returns count removed."""
    if not paths:
        return 0
    now = time.time()
    removed = 0
    for session_id, path in list(paths.items()):
        try:
            stale = not path.exists()
            if path.exists():
                stale = now - path.stat().st_mtime > ttl_sec
            if stale:
                path.unlink(missing_ok=True)
                paths.pop(session_id, None)
                removed += 1
        except OSError as exc:
            logger.debug("voice_session_sweep_failed id=%s err=%s", session_id, exc)
            paths.pop(session_id, None)
            removed += 1

    if len(paths) > max_entries:
        ranked = sorted(
            paths.items(),
            key=lambda item: item[1].stat().st_mtime if item[1].exists() else 0,
        )
        for session_id, path in ranked[: len(paths) - max_entries]:
            try:
                path.unlink(missing_ok=True)
            except OSError:
                pass
            paths.pop(session_id, None)
            removed += 1

    if removed:
        logger.info("voice_live_sessions_swept removed=%s remaining=%s", removed, len(paths))
    return removed
