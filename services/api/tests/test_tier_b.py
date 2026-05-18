"""Tier B — compose / write macOS tools (comprehension routing)."""

from app.agents.reasoning.comprehension import comprehend
from app.agents.reasoning.time_parse import parse_event_datetime
from app.core.tier_b import TIER_B_SHIPPED_TOOLS


def test_tier_b_tool_manifest():
    assert "calendar_create_event" in TIER_B_SHIPPED_TOOLS
    assert "mail_compose" in TIER_B_SHIPPED_TOOLS
    assert "messages_open_chat" in TIER_B_SHIPPED_TOOLS


def test_comprehend_mail_unread():
    graph = comprehend("do I have any unread email")
    assert any(t.tool == "mail_unread_count" for t in graph.tasks)


def test_comprehend_calendar_create():
    graph = comprehend("schedule dentist appointment at 2pm tomorrow")
    task = next(t for t in graph.tasks if t.tool == "calendar_create_event")
    assert "dentist" in task.arguments["title"].lower()
    assert "start_iso" in task.arguments


def test_comprehend_mail_compose_slots():
    graph = comprehend("compose email to sam@example.com about invoices")
    task = next(t for t in graph.tasks if t.tool == "mail_compose")
    assert "sam" in task.arguments["to"].lower()
    assert "invoice" in task.arguments["subject"].lower()


def test_comprehend_messages_open():
    graph = comprehend("open messages with Sarah")
    task = next(t for t in graph.tasks if t.tool == "messages_open_chat")
    assert task.arguments["buddy"] == "Sarah"


def test_comprehend_notes_append():
    graph = comprehend("append extra context to note API design")
    task = next(t for t in graph.tasks if t.tool == "notes_append")
    assert "extra context" in task.arguments["body"].lower()
    assert "api design" in task.arguments["title"].lower()


def test_parse_event_datetime_tomorrow_at_time():
    due = parse_event_datetime("team sync at 3pm tomorrow")
    assert due is not None
    assert due.hour in (15, 3)  # 3pm local


def test_parse_event_datetime_next_weekday():
    due = parse_event_datetime("schedule roadmap review next monday at 10am")
    assert due is not None
    assert due.hour == 10


def test_parse_event_datetime_weekend_noon():
    due = parse_event_datetime("schedule family brunch this weekend at noon")
    assert due is not None
    assert due.hour == 12


def test_parse_event_datetime_quarter_past():
    due = parse_event_datetime("schedule project sync next tuesday at quarter past 3")
    assert due is not None
    assert due.minute == 15


def test_parse_event_datetime_eod():
    due = parse_event_datetime("schedule report wrap-up by eod")
    assert due is not None
    assert due.hour == 17
