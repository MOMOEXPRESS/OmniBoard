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


def test_comprehend_compound_no_bleed_into_search_or_notes():
    graph = comprehend(
        "open Safari and search for Trump news and add a reminder to call mom and leave a note saying hi"
    )
    search = next(t for t in graph.tasks if t.tool == "safari_search")
    rem = next(t for t in graph.tasks if t.tool == "reminders_add")
    note = next(t for t in graph.tasks if t.tool == "notes_create")
    assert "reminder" not in search.arguments["query"].lower()
    assert "note" not in search.arguments["query"].lower()
    assert "safari" not in rem.arguments["title"].lower()
    assert rem.arguments["title"].lower() == "call mom"
    assert note.arguments["body"].lower() == "hi"
    assert "open safari" not in note.arguments["body"].lower()


def test_comprehend_write_hi_in_notes():
    graph = comprehend("write hi in notes")
    note = next(t for t in graph.tasks if t.tool == "notes_create")
    assert note.arguments["body"].lower() == "hi"


def test_comprehend_search_up_in_safari():
    graph = comprehend("search up Donald Trump in Safari")
    search = next(t for t in graph.tasks if t.tool == "safari_search")
    assert "donald trump" in search.arguments["query"].lower()
    assert not search.arguments["query"].lower().startswith("up ")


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


def test_comprehend_open_reminders_is_not_reminder_content():
    graph = comprehend("open reminders and add a reminder to submit report at 5 pm")
    tools = [t.tool for t in graph.tasks]
    assert "launch_app" in tools or "launch_installed_app" in tools
    reminders = [t for t in graph.tasks if t.tool == "reminders_add"]
    assert len(reminders) == 1
    assert reminders[0].arguments["title"].lower() == "submit report"


def test_comprehend_reminder_not_misparsed_as_calendar():
    graph = comprehend("search up for best sushi in paris and remind me to book a table tomorrow")
    tools = [t.tool for t in graph.tasks]
    assert "safari_search" in tools
    assert "reminders_add" in tools
    assert "calendar_create_event" not in tools
    reminder = next(t for t in graph.tasks if t.tool == "reminders_add")
    assert "book a table" in reminder.arguments["title"].lower()


def test_comprehend_write_note_in_notes_saying():
    graph = comprehend("write a note in notes saying hi")
    note = next(t for t in graph.tasks if t.tool == "notes_create")
    assert note.arguments["body"].lower() == "hi"


def test_comprehend_put_that_in_notes_uses_prior_query():
    graph = comprehend("open safari and then search bitcoin price and put that in notes")
    tools = [t.tool for t in graph.tasks]
    assert "safari_search" in tools
    note = next(t for t in graph.tasks if t.tool == "notes_create")
    assert "bitcoin price" in note.arguments["body"].lower()


def test_comprehend_set_reminder_next_weekday_title_clean():
    graph = comprehend("set a reminder for next monday to submit expense report")
    rem = next(t for t in graph.tasks if t.tool == "reminders_add")
    assert rem.arguments["title"].lower() == "submit expense report"


def test_comprehend_set_reminder_half_hour_title_clean():
    graph = comprehend("set a reminder in half an hour to stretch")
    rem = next(t for t in graph.tasks if t.tool == "reminders_add")
    assert rem.arguments["title"].lower() == "stretch"


def test_comprehend_set_reminder_eod_title_clean():
    graph = comprehend("set a reminder by eod to submit status report")
    rem = next(t for t in graph.tasks if t.tool == "reminders_add")
    assert rem.arguments["title"].lower() == "submit status report"


def test_comprehend_set_reminder_tomorrow_morning_title_clean():
    graph = comprehend("set a reminder tomorrow morning to call the bank")
    rem = next(t for t in graph.tasks if t.tool == "reminders_add")
    assert rem.arguments["title"].lower() == "call the bank"
