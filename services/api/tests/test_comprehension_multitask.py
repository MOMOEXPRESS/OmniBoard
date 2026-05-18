"""P1 comprehension — multi-task segmentation and execution."""

import json

import pytest

from app.agents.reasoning.aggregator import aggregate_reply
from app.agents.reasoning.comprehension import comprehend, segment_utterance, should_run_deterministic
from app.agents.reasoning.task_executor import _run_one, execute_graph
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


def test_parse_due_tomorrow_without_clock_time():
    due = parse_due_datetime("add a reminder for tomorrow to pay rent")
    assert due is not None
    assert due.hour == 9


def test_comprehend_reminder_tomorrow_sets_due():
    graph = comprehend("add a reminder for tomorrow to pay rent")
    rem = next(t for t in graph.tasks if t.tool == "reminders_add")
    assert "pay rent" in rem.arguments["title"].lower()
    assert rem.arguments.get("due_iso")


def test_parse_due_relative_in_hours():
    due = parse_due_datetime("set a reminder in 2 hours to stretch")
    assert due is not None


def test_parse_due_in_half_hour():
    due = parse_due_datetime("set a reminder in half an hour to stretch")
    assert due is not None


def test_parse_due_tonight_defaults_to_evening():
    due = parse_due_datetime("remind me tonight to review roadmap")
    assert due is not None
    assert due.hour == 20


def test_comprehend_set_reminder_in_hours():
    graph = comprehend("set a reminder in 2 hours to stretch")
    rem = next(t for t in graph.tasks if t.tool == "reminders_add")
    assert rem.arguments["title"].lower() == "stretch"
    assert rem.arguments.get("due_iso")


def test_comprehend_set_reminder_in_half_hour():
    graph = comprehend("set a reminder in half an hour to stretch")
    rem = next(t for t in graph.tasks if t.tool == "reminders_add")
    assert rem.arguments["title"].lower() == "stretch"
    assert rem.arguments.get("due_iso")


def test_comprehend_set_reminder_quarter_past():
    graph = comprehend("set a reminder to call mom at quarter past 3")
    rem = next(t for t in graph.tasks if t.tool == "reminders_add")
    assert rem.arguments["title"].lower() == "call mom"
    assert rem.arguments.get("due_iso")


def test_comprehend_set_reminder_noon():
    graph = comprehend("set a reminder to check lunch options at noon")
    rem = next(t for t in graph.tasks if t.tool == "reminders_add")
    assert rem.arguments["title"].lower() == "check lunch options"
    assert rem.arguments.get("due_iso")


def test_comprehend_set_reminder_this_weekend():
    graph = comprehend("set a reminder this weekend to clean the garage")
    rem = next(t for t in graph.tasks if t.tool == "reminders_add")
    assert rem.arguments["title"].lower() == "clean the garage"
    assert rem.arguments.get("due_iso")


def test_comprehend_set_reminder_couple_hours():
    graph = comprehend("set a reminder in a couple of hours to send follow up")
    rem = next(t for t in graph.tasks if t.tool == "reminders_add")
    assert rem.arguments["title"].lower() == "send follow up"
    assert rem.arguments.get("due_iso")


def test_comprehend_set_reminder_few_minutes():
    graph = comprehend("set a reminder in a few minutes to check the oven")
    rem = next(t for t in graph.tasks if t.tool == "reminders_add")
    assert rem.arguments["title"].lower() == "check the oven"
    assert rem.arguments.get("due_iso")


def test_comprehend_set_reminder_eod():
    graph = comprehend("set a reminder by eod to submit status report")
    rem = next(t for t in graph.tasks if t.tool == "reminders_add")
    assert rem.arguments["title"].lower() == "submit status report"
    assert rem.arguments.get("due_iso")


def test_comprehend_set_reminder_tomorrow_morning():
    graph = comprehend("set a reminder tomorrow morning to call the bank")
    rem = next(t for t in graph.tasks if t.tool == "reminders_add")
    assert rem.arguments["title"].lower() == "call the bank"
    assert rem.arguments.get("due_iso")


def test_comprehend_three_task_chain_no_slot_bleed():
    graph = comprehend(
        "open safari, search for weather in paris, add a reminder to pack an umbrella tonight, and write a note saying check metro delays"
    )
    tools = [t.tool for t in graph.tasks]
    assert "safari_search" in tools
    assert "reminders_add" in tools
    assert "notes_create" in tools
    rem = next(t for t in graph.tasks if t.tool == "reminders_add")
    note = next(t for t in graph.tasks if t.tool == "notes_create")
    assert rem.arguments["title"].lower() == "pack an umbrella"
    assert note.arguments["body"].lower() == "check metro delays"


def test_comprehend_calendar_reminder_note_disambiguation():
    graph = comprehend(
        "schedule roadmap review next monday at 10am, then add a reminder in 2 hours to send agenda, and write a note saying prepare budget sheet"
    )
    tools = [t.tool for t in graph.tasks]
    assert "calendar_create_event" in tools
    assert "reminders_add" in tools
    assert "notes_create" in tools
    cal = next(t for t in graph.tasks if t.tool == "calendar_create_event")
    rem = next(t for t in graph.tasks if t.tool == "reminders_add")
    note = next(t for t in graph.tasks if t.tool == "notes_create")
    assert "roadmap review" in cal.arguments["title"].lower()
    assert "send agenda" in rem.arguments["title"].lower()
    assert note.arguments["body"].lower() == "prepare budget sheet"


def test_comprehend_chain_with_finally_keyword():
    graph = comprehend(
        "open safari and search for best laptops, next set a reminder in a couple of hours to compare prices, finally write a note saying shortlist 3 options"
    )
    tools = [t.tool for t in graph.tasks]
    assert "safari_search" in tools
    assert "reminders_add" in tools
    assert "notes_create" in tools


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


def test_aggregate_partial_and_failure_honesty():
    from app.agents.reasoning.task_graph import TaskRunResult

    t1 = PlannedTask("a", "", "web_search", "safari_search", {"query": "market news"})
    t2 = PlannedTask("b", "", "reminder_create", "reminders_add", {"title": "buy milk"})
    results = [
        TaskRunResult(
            "a",
            "safari_search",
            True,
            raw_json=json.dumps({"ok": True, "partial": True, "error": "tab read timeout"}),
        ),
        TaskRunResult(
            "b",
            "reminders_add",
            False,
            error="permission denied",
            raw_json=json.dumps({"ok": False, "error": "permission denied"}),
        ),
    ]
    reply = aggregate_reply([t1, t2], results)
    assert "Completed 1 step(s); 1 failed." in reply
    assert "Partially completed search: tab read timeout." in reply
    assert "Couldn't add reminder" in reply
    assert "permission denied" in reply


def test_execute_graph_emits_progress_and_result_status(monkeypatch):
    import asyncio
    import json as json_lib

    from app.agents.reasoning import task_executor as te

    emitted: list[tuple[str, str]] = []

    async def fake_emit(message: str, *, phase: str = "working"):
        emitted.append((message, phase))

    def fake_execute_tool(name: str, args):
        if name == "safari_search":
            return json_lib.dumps({"ok": True, "summary": "Top results for weather"})
        return json_lib.dumps({"ok": False, "error": "blocked by permissions"})

    monkeypatch.setattr(te, "emit_ui_status_runtime", fake_emit)
    monkeypatch.setattr(te, "execute_tool", fake_execute_tool)

    graph = TaskGraph(
        tasks=[
            PlannedTask("a", "search", "safari_search", "safari_search", {"query": "weather"}),
            PlannedTask("b", "remind", "reminder_create", "reminders_add", {"title": "buy milk"}),
        ],
        raw_text="",
    )
    results = asyncio.run(execute_graph(graph))
    assert len(results) == 2
    working = [m for (m, p) in emitted if p == "working"]
    done = [m for (m, p) in emitted if p in ("idle", "error")]
    assert any("Searching" in m for m in working)
    assert any("Adding reminder" in m for m in working)
    assert any("Top results for weather" in m for m in done)
    assert any("Couldn't add reminder" in m and "blocked by permissions" in m for m in done)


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
