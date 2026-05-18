"""
Plugin lifecycle — registers mock connectors today; real OAuth later.

WHY a manager: `lifespan` can call `startup()` / `shutdown()` in one place while
routers read the same singleton for diagnostics snapshots.
"""

from __future__ import annotations

import logging
from typing import Any, Dict, List, Optional

from app.connectors.plugins.base import BaseConnector
from app.connectors.plugins.mock_discord import MockDiscordConnector
from app.connectors.plugins.mock_gmail import MockGmailConnector
from app.db.session import SessionLocal
from app.models.connector_permission_model import ConnectorPermission
from app.models.settings_model import Setting

logger = logging.getLogger(__name__)


class PluginLifecycleManager:
    """Owns connector instances and coordinates process hooks."""

    def __init__(self) -> None:
        # Mocks only — swap for real connectors once OAuth flows exist.
        self._connectors: List[BaseConnector] = [MockGmailConnector(), MockDiscordConnector()]
        self._started = False

    def startup(self) -> None:
        if self._started:
            return
        for connector in self._connectors:
            connector.on_startup()
        self._started = True
        logger.info("integration_plugins_started count=%s", len(self._connectors))

    def shutdown(self) -> None:
        if not self._started:
            return
        for connector in self._connectors:
            connector.on_shutdown()
        self._started = False
        logger.info("integration_plugins_stopped")

    def describe(self) -> List[dict]:
        return [c.describe() for c in self._connectors]

    def execute_connector(self, connector_id: str, action: str, args: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        db = SessionLocal()
        try:
            master = db.get(Setting, "feature.connectors_master")
            if not master or str(master.value).strip().lower() not in {"1", "true", "yes", "on"}:
                return {
                    "ok": False,
                    "error": "connectors_master_disabled",
                    "detail": "feature.connectors_master must be enabled in Settings/SQLite before any connector executes.",
                }
            perm = db.get(ConnectorPermission, connector_id)
            if not perm or not perm.allow_execute:
                return {"ok": False, "error": "permission_denied", "detail": "allow_execute is false for this connector"}
            for connector in self._connectors:
                if connector.id == connector_id:
                    return connector.execute(action, args or {})
            return {"ok": False, "error": "unknown_connector", "detail": connector_id}
        finally:
            db.close()


_lifecycle: Optional[PluginLifecycleManager] = None


def get_plugin_lifecycle() -> PluginLifecycleManager:
    """Process-wide singleton — safe to import from routers."""
    global _lifecycle
    if _lifecycle is None:
        _lifecycle = PluginLifecycleManager()
    return _lifecycle
