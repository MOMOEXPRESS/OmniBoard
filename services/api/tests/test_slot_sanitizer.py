"""Slot sanitizer — voice phrasing must not leak into tool arguments."""

from app.agents.reasoning.comprehension import comprehend
from app.agents.reasoning.slot_sanitizer import clean_note_body, clean_reminder_title, clean_search_query
from app.agents.reasoning.turn_context import TurnContext


def test_clean_search_query_strips_safari_channel():
    assert clean_search_query("on Safari latest news on Donald Trump") == "latest news on Donald Trump"
    assert clean_search_query("latest news on Donald Trump on Safari") == "latest news on Donald Trump"


def test_clean_reminder_title_strips_command_words():
    assert clean_reminder_title("add a reminder to buy milk") == "buy milk"
    assert clean_reminder_title("remind me to call mom") == "call mom"


def test_comprehend_safari_channel_first_word_order():
    graph = comprehend("look up on Safari latest news on Donald Trump")
    search = next(t for t in graph.tasks if t.tool == "safari_search")
    assert "safari" not in search.arguments["query"].lower().split()[:2]
    assert "Donald Trump" in search.arguments["query"]


def test_comprehend_reminder_anaphora_from_prior_search():
    graph = comprehend(
        "search for latest news on Donald Trump and add a reminder to do this tomorrow"
    )
    rem = next(t for t in graph.tasks if t.tool == "reminders_add")
    title = rem.arguments["title"].lower()
    assert "add a reminder" not in title
    assert "donald trump" in title or "news" in title


def test_clean_note_body_strips_command():
    assert clean_note_body("leave a note about Trump research summary") == "Trump research summary"


def test_comprehend_notes_create():
    graph = comprehend("leave a note about meeting prep for Monday")
    note = next(t for t in graph.tasks if t.tool == "notes_create")
    body = note.arguments.get("body", "").lower()
    assert "leave a note" not in body
    assert "meeting" in body or "monday" in body


def test_comprehend_cross_turn_anaphora():
    ctx = TurnContext.from_messages(
        [
            {"role": "user", "content": "search for latest news on Donald Trump"},
            {"role": "assistant", "content": "Opened search."},
        ],
        current_text="add a reminder to do that tomorrow",
    )
    graph = comprehend("add a reminder to do that tomorrow", context=ctx)
    rem = next(t for t in graph.tasks if t.tool == "reminders_add")
    title = rem.arguments["title"].lower()
    assert "add a reminder" not in title
    assert "trump" in title or "news" in title
