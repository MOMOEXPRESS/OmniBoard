"""Mock Gmail connector — deterministic diagnostics only."""

from __future__ import annotations

from typing import Any, Dict

from app.connectors.plugins.base import BaseConnector


class MockGmailConnector(BaseConnector):
    id = "mock_gmail"

    def describe(self) -> Dict[str, Any]:
        return {"id": self.id, "kind": "email", "status": "mock", "auth": "none"}

    def execute(self, action: str, args: Dict[str, Any] | None = None) -> Dict[str, Any]:
        return {"ok": True, "connector": self.id, "action": action, "args": args or {}}
