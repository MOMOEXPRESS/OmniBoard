"""
Structured logging setup for FastAPI + uvicorn.

WHY: JSON lines are easy to grep in terminals and ship to log aggregators later
without adopting heavy frameworks. Beginners can switch to plain text via env.
"""

from __future__ import annotations

import json
import logging
import sys
from datetime import datetime, timezone
from typing import Any, Dict


class JsonFormatter(logging.Formatter):
    """Emit one JSON object per line (newline-delimited)."""

    def format(self, record: logging.LogRecord) -> str:
        payload: Dict[str, Any] = {
            "ts": datetime.now(timezone.utc).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }
        # Optional extras (middleware attaches `request_id` on the LogRecord)
        rid = getattr(record, "request_id", None)
        if rid:
            payload["request_id"] = rid
        if record.exc_info:
            payload["exc_info"] = self.formatException(record.exc_info)
        return json.dumps(payload, default=str)


class PlainFormatter(logging.Formatter):
    """Human-readable fallback for local dev terminals."""

    def __init__(self) -> None:
        super().__init__(fmt="%(asctime)s %(levelname)s [%(name)s] %(message)s")


def setup_logging(*, json_logs: bool, level_name: str) -> None:
    """
    Configure root logging once per process.

    Call from `app.main` before constructing the FastAPI app so import-time
    loggers inherit the same handlers.
    """
    level = getattr(logging, level_name.upper(), logging.INFO)
    root = logging.getLogger()
    root.handlers.clear()
    root.setLevel(level)

    handler = logging.StreamHandler(sys.stdout)
    handler.setLevel(level)
    handler.setFormatter(JsonFormatter() if json_logs else PlainFormatter())
    root.addHandler(handler)

    # Reduce noisy third-party loggers in dev while keeping errors visible.
    logging.getLogger("httpx").setLevel(logging.WARNING)
    logging.getLogger("httpcore").setLevel(logging.WARNING)
    logging.getLogger("chromadb").setLevel(logging.WARNING)
