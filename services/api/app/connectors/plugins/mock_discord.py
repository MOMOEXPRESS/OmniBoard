"""Mock Discord connector — deterministic diagnostics only."""

from __future__ import annotations

from typing import Any, Dict

from app.connectors.plugins.base import BaseConnector


class MockDiscordConnector(BaseConnector):
    id = "mock_discord"

    def describe(self) -> Dict[str, Any]:
        return {"id": self.id, "kind": "chat", "status": "mock", "auth": "none"}

    def execute(self, action: str, args: Dict[str, Any] | None = None) -> Dict[str, Any]:
        return {"ok": True, "connector": self.id, "action": action, "args": args or {}}
