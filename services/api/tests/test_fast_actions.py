"""Instant launch path without Ollama."""

from app.agents.tools.fast_actions import try_fast_launch_reply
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
