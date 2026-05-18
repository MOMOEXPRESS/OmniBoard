"""Instant launch path without Ollama."""

import json

from app.agents.tools.fast_actions import try_fast_launch_reply, try_fast_search_reply
from app.core.config import get_settings
from app.services import automation as automation_service


def test_fast_launch_open_safari(monkeypatch):
    monkeypatch.setenv("OMNIBOARD_AUTOMATION_ALLOWED_APPS", "Safari")
    get_settings.cache_clear()
    monkeypatch.setattr(automation_service, "launch_desktop_app", lambda app_id, timeout_sec=8.0: "ok")
    assert try_fast_launch_reply("Open Safari") == "Opened Safari."


def test_fast_launch_chatty_open(monkeypatch):
    monkeypatch.setenv("OMNIBOARD_AUTOMATION_ALLOWED_APPS", "Safari")
    get_settings.cache_clear()
    monkeypatch.setattr(automation_service, "launch_desktop_app", lambda app_id, timeout_sec=8.0: "ok")
    assert try_fast_launch_reply("can you open Safari for me") == "Opened Safari."


def test_open_safari_not_safari_click():
    from app.agents.reasoning.comprehension import comprehend

    graph = comprehend("open Safari")
    assert graph.tasks
    assert graph.tasks[0].tool == "launch_app"
    assert graph.tasks[0].arguments.get("app_id", "").lower() == "safari"


def test_fast_search_reports_partial_failure(monkeypatch):
    from app.agents.tools import fast_actions as fa

    monkeypatch.setattr(
        fa,
        "execute_tool",
        lambda _name, _args: json.dumps(
            {"ok": True, "partial": True, "error": "tab read timeout"}
        ),
    )
    reply = try_fast_search_reply("search for weather in paris")
    assert reply is not None
    assert "Partially completed Safari search" in reply
    assert "tab read timeout" in reply


def test_fast_search_reports_failure_reason(monkeypatch):
    from app.agents.tools import fast_actions as fa

    monkeypatch.setattr(
        fa,
        "execute_tool",
        lambda _name, _args: json.dumps({"ok": False, "error": "automation disabled"}),
    )
    reply = try_fast_search_reply("search for weather in paris")
    assert reply == "Couldn't search in Safari: automation disabled"
