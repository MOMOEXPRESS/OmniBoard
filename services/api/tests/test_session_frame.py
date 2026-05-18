"""Phase 3 — session frame memory across turns."""

from app.agents.reasoning.comprehension import comprehend
from app.agents.reasoning.session_frame import clear_session_frame, get_session_frame, update_frame_from_results
from app.agents.reasoning.task_graph import PlannedTask, TaskRunResult
from app.agents.reasoning.turn_context import TurnContext


def test_session_frame_updates_from_results():
    clear_session_frame("conv-1")
    tasks = [
        PlannedTask("a", "", "safari_search", "safari_search", {"query": "Trump news"}, confidence=0.9),
        PlannedTask("b", "", "reminder_create", "reminders_add", {"title": "review"}, confidence=0.9),
    ]
    results = [
        TaskRunResult(task_id="a", tool="safari_search", ok=True, raw_json="{}"),
        TaskRunResult(task_id="b", tool="reminders_add", ok=True, raw_json="{}"),
    ]
    frame = update_frame_from_results("conv-1", tasks, results, planner="rules")
    assert frame.last_search_query == "Trump news"
    assert frame.last_reminder_title == "review"


def test_cross_turn_anaphora_with_session_frame():
    clear_session_frame("conv-2")
    update_frame_from_results(
        "conv-2",
        [PlannedTask("s", "", "safari_search", "safari_search", {"query": "Paris weather"}, confidence=0.9)],
        [TaskRunResult(task_id="s", tool="safari_search", ok=True, raw_json="{}")],
        planner="rules",
    )
    ctx = TurnContext.from_messages(
        [{"role": "user", "content": "search Paris weather"}],
        current_text="add a reminder to do that tomorrow",
        conversation_id="conv-2",
    )
    graph = comprehend("add a reminder to do that tomorrow", context=ctx)
    rem = next(t for t in graph.tasks if t.tool == "reminders_add")
    assert "paris" in rem.arguments["title"].lower() or "weather" in rem.arguments["title"].lower()
