"""P1 comprehension — multi-task segmentation and execution."""

import json

import pytest

from app.agents.reasoning.aggregator import aggregate_reply
from app.agents.reasoning.comprehension import comprehend, segment_utterance, should_run_deterministic
from app.agents.reasoning.task_executor import _run_one
from app.agents.reasoning.task_graph import PlannedTask, TaskGraph
from app.agents.reasoning.time_parse import parse_due_datetime
from app.core.config import get_settings
from app.services import automation as automation_service


def test_segment_compound_open_and_reminder():
    parts = segment_utterance("Open Safari and add a reminder to buy milk at 3:50 PM")
    assert len(parts) >= 2
    assert any("safari" in p.lower() for p in parts)
    assert any("reminder" in p.lower() for p in parts)


def test_comprehend_safari_open_url():
    graph = comprehend("open https://news.ycombinator.com in safari")
    assert any(t.tool == "safari_open_url" for t in graph.tasks)


def test_comprehend_safari_read_page():
    graph = comprehend("read the safari page")
    assert any(t.tool == "safari_read_page" for t in graph.tasks)


def test_comprehend_safari_click_first_result():
    graph = comprehend("click on the first search result in safari")
    assert any(t.tool == "safari_click" for t in graph.tasks)
    click = next(t for t in graph.tasks if t.tool == "safari_click")
    assert click.arguments.get("result_index") == 1


def test_comprehend_safari_click_link_text():
    graph = comprehend("click on the link for Wikipedia in safari")
    assert any(t.tool == "safari_click" for t in graph.tasks)


def test_comprehend_safari_search_combined():
    graph = comprehend("Open Safari and search for latest news on Donald Trump")
    assert len(graph.tasks) >= 1
    assert any(t.tool == "safari_search" for t in graph.tasks)
    search = next(t for t in graph.tasks if t.tool == "safari_search")
    assert "trump" in search.arguments.get("query", "").lower() or "news" in search.arguments.get("query", "").lower()


def test_comprehend_safari_and_milk():
    graph = comprehend("Open Safari and add a reminder to buy milk at 3:50 PM")
    assert len(graph.tasks) == 2
    tools = {t.tool for t in graph.tasks}
    assert "launch_app" in tools
    assert "reminders_add" in tools
    rem = next(t for t in graph.tasks if t.tool == "reminders_add")
    assert "buy milk" in rem.arguments.get("title", "").lower()
    assert rem.arguments.get("due_iso")


def test_parse_due_time():
    due = parse_due_datetime("remind me to buy milk at 3:50 PM")
    assert due is not None
    assert due.hour == 15
    assert due.minute == 50


def test_execution_waves_parallel():
    t1 = PlannedTask("a", "open Safari", "launch_app", "launch_app", {"app_id": "Safari"})
    t2 = PlannedTask("b", "remind milk", "reminder_create", "reminders_add", {"title": "milk"})
    graph = TaskGraph(tasks=[t1, t2], raw_text="")
    waves = graph.execution_waves()
    assert len(waves) == 1
    assert len(waves[0]) == 2


def test_aggregate_mixed_results():
    t1 = PlannedTask("a", "", "launch_app", "launch_app", {"app_id": "Safari"})
    t2 = PlannedTask("b", "", "reminder_create", "reminders_add", {"title": "buy milk"})
    from app.agents.reasoning.task_graph import TaskRunResult

    results = [
        TaskRunResult("a", "launch_app", True, raw_json=json.dumps({"ok": True})),
        TaskRunResult(
            "b",
            "reminders_add",
            True,
            detail='Added reminder "buy milk".',
            raw_json=json.dumps({"ok": True, "detail": 'Added reminder "buy milk".'}),
        ),
    ]
    reply = aggregate_reply([t1, t2], results)
    assert "Opened Safari" in reply
    assert "buy milk" in reply


def test_comprehend_fuzzy_launch(monkeypatch):
    monkeypatch.setenv("OMNIBOARD_AUTOMATION_ALLOWED_APPS", "Safari")
    get_settings.cache_clear()
    graph = comprehend("open safri and add a reminder to buy milk at 350pm")
    launch = next(t for t in graph.tasks if t.tool == "launch_app")
    assert launch.arguments["app_id"] == "Safari"
    assert launch.confidence >= 0.75


def test_run_launch_allowlisted(monkeypatch):
    monkeypatch.setenv("OMNIBOARD_AUTOMATION_ALLOWED_APPS", "Safari")
    get_settings.cache_clear()
    monkeypatch.setattr(
        automation_service,
        "launch_desktop_app",
        lambda app_id, timeout_sec=8.0: "ok",
    )
    task = PlannedTask("x", "", "launch_app", "launch_app", {"app_id": "Safari"}, confidence=1.0)
    result = _run_one(task)
    assert result.ok is True


def test_try_comprehension_reply_compound(monkeypatch):
    import asyncio

    from app.agents.reasoning import task_executor as te
    from app.agents.reasoning.task_pipeline import try_comprehension_reply

    monkeypatch.setenv("OMNIBOARD_AUTOMATION_ALLOWED_APPS", "Safari")
    monkeypatch.setenv("OMNIBOARD_COMPREHENSION_ENABLED", "true")
    get_settings.cache_clear()

    def fake_execute_tool(name: str, args):
        if name == "launch_app":
            return json.dumps({"ok": True, "app_id": args.get("app_id")})
        if name == "reminders_add":
            return json.dumps({"ok": True, "detail": f'Added reminder "{args.get("title")}".'})
        return json.dumps({"ok": True})

    monkeypatch.setattr(te, "execute_tool", fake_execute_tool)

    reply = asyncio.run(try_comprehension_reply("Open Safari and add a reminder to buy milk at 3:50 PM"))
    assert reply is not None
    assert "Opened Safari" in reply
    assert "buy milk" in reply
