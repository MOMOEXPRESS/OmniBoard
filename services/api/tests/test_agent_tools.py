"""Agent tool registry and executor."""

import asyncio
import json

import pytest

from app.core.config import get_settings
from app.agents.tools.agent_loop import _try_regex_launch
from app.agents.tools.executor import ToolExecutionError, execute_tool
from app.agents.tools.registry import OLLAMA_TOOL_DEFINITIONS, TOOL_NAMES
from app.services import automation as automation_service


def test_registry_has_launch_app():
    assert "launch_app" in TOOL_NAMES
    names = [t["function"]["name"] for t in OLLAMA_TOOL_DEFINITIONS]
    assert "launch_app" in names


def test_regex_launch_parses_open_safari():
    step = asyncio.run(_try_regex_launch("open Safari"))
    assert step is not None
    assert step.tool == "launch_app"
    assert step.arguments.get("app_id") == "Safari"


def test_list_allowed_apps_empty_by_default():
    out = json.loads(execute_tool("list_allowed_apps", {}))
    assert out["ok"] is True
    assert isinstance(out["apps"], list)


def test_launch_app_not_allowlisted(monkeypatch):
    monkeypatch.setenv("OMNIBOARD_AUTOMATION_ALLOWED_APPS", "Calculator")
    get_settings.cache_clear()
    out = json.loads(execute_tool("launch_app", {"app_id": "Safari"}))
    assert out["ok"] is False
    assert "allow" in out.get("error", "").lower() or "allow-listed" in out.get("error", "").lower()


def test_launch_app_allowlisted(monkeypatch):
    monkeypatch.setenv("OMNIBOARD_AUTOMATION_ALLOWED_APPS", "Safari")
    get_settings.cache_clear()
    monkeypatch.setattr(
        automation_service,
        "launch_desktop_app",
        lambda app_id, timeout_sec=8.0: "launched-test",
    )
    out = json.loads(execute_tool("launch_app", {"app_id": "Safari"}))
    assert out["ok"] is True


def test_unknown_tool_raises():
    with pytest.raises(ToolExecutionError):
        execute_tool("nonexistent_tool", {})


def test_open_safari_not_trivial():
    from app.agents.reasoning.fast_path import is_action_request, is_trivial_message

    assert is_action_request("Open Safari")
    assert not is_trivial_message("Open Safari")
