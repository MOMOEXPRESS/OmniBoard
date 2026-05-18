"""macOS service tools (mocked AppleScript)."""

import json
import sys

import pytest

from app.agents.tools.executor import ToolExecutionError, execute_tool
from app.agents.tools.fast_actions import try_fast_macos_reply
from app.agents.tools.registry import TOOL_NAMES
from app.services.macos import calendar as calendar_svc
from app.services.macos import contacts as contacts_svc
from app.services.macos import reminders as reminders_svc


def test_registry_has_macos_tools():
    for name in (
        "calendar_list_events",
        "maps_open",
        "maps_directions",
        "contacts_search",
        "reminders_list",
        "reminders_add",
    ):
        assert name in TOOL_NAMES


def test_calendar_list_events_parses_script_output(monkeypatch):
    fake = "Work|||Standup|||Monday, May 15, 2026 9:00:00 AM|||Monday, May 15, 2026 9:30:00 AM|||Zoom\n"
    monkeypatch.setattr(calendar_svc, "run_applescript", lambda _s, timeout_sec=20.0: fake)
    events = calendar_svc.list_events(range_hint="today", limit=5)
    assert len(events) == 1
    assert events[0].title == "Standup"
    assert events[0].calendar == "Work"


def test_calendar_fast_reply(monkeypatch):
    monkeypatch.setattr(
        calendar_svc,
        "list_events",
        lambda **kwargs: [
            calendar_svc.CalendarEvent(
                calendar="Home",
                title="Dentist",
                start="Mon 2pm",
                end="Mon 3pm",
            )
        ],
    )
    reply = try_fast_macos_reply("What's on my calendar tomorrow?")
    assert reply is not None
    assert "Dentist" in reply


def test_executor_calendar_list(monkeypatch):
    monkeypatch.setattr(
        calendar_svc,
        "list_events",
        lambda **kwargs: [
            calendar_svc.CalendarEvent(calendar="Home", title="Lunch", start="12pm", end="1pm")
        ],
    )
    out = json.loads(execute_tool("calendar_list_events", {"range_hint": "today"}))
    assert out["ok"] is True
    assert out["count"] == 1
    assert "Lunch" in out["summary"]


def test_contacts_search(monkeypatch):
    monkeypatch.setattr(
        contacts_svc,
        "run_applescript",
        lambda _s, timeout_sec=15.0: "Alex Chen|||alex@example.com, |||555-0100, \n",
    )
    matches = contacts_svc.search_contacts("Alex")
    assert len(matches) == 1
    assert matches[0].name == "Alex Chen"


def test_reminders_add_executor(monkeypatch):
    monkeypatch.setattr(reminders_svc, "run_applescript", lambda _s, timeout_sec=15.0: "ok")
    out = json.loads(execute_tool("reminders_add", {"title": "Buy milk"}))
    assert out["ok"] is True
    assert "Buy milk" in out["detail"]


def test_maps_directions_requires_destination():
    with pytest.raises(ToolExecutionError):
        execute_tool("maps_directions", {})


@pytest.mark.skipif(sys.platform != "darwin", reason="maps uses open on macOS")
def test_maps_open_mocked(monkeypatch):
    calls: list[list[str]] = []

    def fake_run(cmd, **kwargs):
        calls.append(cmd)
        return type("P", (), {"returncode": 0})()

    monkeypatch.setattr("app.services.macos.maps.subprocess.run", fake_run)
    out = json.loads(execute_tool("maps_open", {"query": "Apple Park"}))
    assert out["ok"] is True
    assert calls and "open" in calls[0]


def test_non_macos_calendar_returns_error(monkeypatch):
    if sys.platform == "darwin":
        pytest.skip("only on non-macOS CI")
    out = json.loads(execute_tool("calendar_list_events", {"range_hint": "today"}))
    assert out["ok"] is False
