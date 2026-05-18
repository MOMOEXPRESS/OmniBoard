"""
Request correlation IDs — propagate `X-Request-ID` or generate a UUID.

WHY: when users paste logs, a stable per-request identifier ties FastAPI logs
to Electron console lines without exposing secrets.
"""

from __future__ import annotations

import logging
import uuid
from typing import Callable

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response

logger = logging.getLogger(__name__)

REQUEST_ID_HEADER = "X-Request-ID"


class RequestIDMiddleware(BaseHTTPMiddleware):
    """Attach `request.state.request_id` and echo the header on the response."""

    def __init__(self, app: Callable, *, header_name: str = REQUEST_ID_HEADER) -> None:
        super().__init__(app)
        self._header_name = header_name

    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        incoming = request.headers.get(self._header_name)
        rid = incoming.strip() if incoming else str(uuid.uuid4())
        request.state.request_id = rid
        response = await call_next(request)
        response.headers[self._header_name] = rid
        return response


class AccessLogMiddleware(BaseHTTPMiddleware):
    """Structured access log line (method path status duration_ms)."""

    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        import time

        start = time.perf_counter()
        response = await call_next(request)
        elapsed_ms = int((time.perf_counter() - start) * 1000)
        rid = getattr(request.state, "request_id", "")
        logger.info(
            "http_request method=%s path=%s status=%s duration_ms=%s request_id=%s",
            request.method,
            request.url.path,
            response.status_code,
            elapsed_ms,
            rid,
            extra={"request_id": rid} if rid else {},
        )
        return response
