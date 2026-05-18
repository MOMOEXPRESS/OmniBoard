"""
Integration connector base class — **not** the LLM `LLMConnector`.

WHY two hierarchies: LLMs stream tokens; Gmail/Discord-style integrations
fetch structured data with different auth + rate limits. Keeping interfaces
separate avoids beginners confusing "model provider" with "workspace connector".
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any, Dict


class BaseConnector(ABC):
    """Minimal contract for mock + future real integration plugins."""

    id: str = "base"

    @abstractmethod
    def describe(self) -> Dict[str, Any]:
        """Safe metadata for `/diagnostics` — no tokens or secrets."""
        raise NotImplementedError

    def on_startup(self) -> None:
        """Hook when the API process starts — mocks no-op."""
        return None

    def on_shutdown(self) -> None:
        """Hook for graceful teardown — mocks no-op."""
        return None

    def execute(self, action: str, args: Dict[str, Any] | None = None) -> Dict[str, Any]:
        """Mock/real workspace actions — gated by `ConnectorPermission.allow_execute`."""
        raise NotImplementedError(f"connector {self.id} does not implement execute")
