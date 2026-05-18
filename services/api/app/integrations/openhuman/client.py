"""
JSON-RPC 2.0 client for the OpenHuman Rust core (`openhuman-core serve`).

Default URL matches upstream: http://127.0.0.1:7788/rpc
"""

from __future__ import annotations

import logging
from typing import Any, Dict, Optional

import httpx

logger = logging.getLogger(__name__)


class OpenHumanError(Exception):
    """Raised when the sidecar returns a JSON-RPC error or is unreachable."""

    def __init__(self, message: str, *, code: Optional[int] = None, data: Any = None) -> None:
        super().__init__(message)
        self.code = code
        self.data = data


class OpenHumanClient:
    """Thin async HTTP client for OpenHuman core methods."""

    def __init__(
        self,
        rpc_url: str,
        *,
        token: Optional[str] = None,
        timeout_sec: float = 120.0,
    ) -> None:
        self.rpc_url = rpc_url.rstrip("/")
        if not self.rpc_url.endswith("/rpc"):
            self.rpc_url = f"{self.rpc_url}/rpc"
        self.token = token
        self.timeout_sec = timeout_sec
        self._id = 0

    def _next_id(self) -> int:
        self._id += 1
        return self._id

    async def call(self, method: str, params: Optional[Dict[str, Any]] = None) -> Any:
        """Invoke a core RPC method and return the `result` field."""
        body = {
            "jsonrpc": "2.0",
            "id": self._next_id(),
            "method": method,
            "params": params or {},
        }
        headers: Dict[str, str] = {"Content-Type": "application/json"}
        if self.token:
            headers["Authorization"] = f"Bearer {self.token}"

        try:
            async with httpx.AsyncClient(timeout=self.timeout_sec) as client:
                resp = await client.post(self.rpc_url, json=body, headers=headers)
        except httpx.RequestError as exc:
            raise OpenHumanError(f"OpenHuman core unreachable at {self.rpc_url}: {exc}") from exc

        if resp.status_code >= 400:
            raise OpenHumanError(
                f"OpenHuman HTTP {resp.status_code}: {resp.text[:500]}",
            )

        payload = resp.json()
        if "error" in payload and payload["error"]:
            err = payload["error"]
            raise OpenHumanError(
                err.get("message", "unknown RPC error"),
                code=err.get("code"),
                data=err.get("data"),
            )
        return payload.get("result")

    async def ping(self) -> Any:
        return await self.call("core.ping")

    async def health_probe(self) -> Dict[str, Any]:
        """Best-effort connectivity check for diagnostics."""
        try:
            result = await self.ping()
            return {"ok": True, "rpc_url": self.rpc_url, "ping": result}
        except OpenHumanError as exc:
            return {"ok": False, "rpc_url": self.rpc_url, "error": str(exc)}
