"""OpenHuman-adapted reasoning layer tests."""

from app.agents.reasoning.fast_path import is_trivial_message
from app.agents.reasoning.intent_router import IntentKind, classify_intent
from app.agents.reasoning.prompt_builder import PROMPT_MARKER, build_system_prompt, is_omniboard_system_message
from app.agents.reasoning.turn_engine import ReasoningTurnEngine


def test_system_prompt_has_marker():
    p = build_system_prompt()
    assert PROMPT_MARKER in p
    assert "Omniboard" in p
    assert is_omniboard_system_message(p)


def test_intent_memory():
    hints = classify_intent("what did we decide last time about the API?")
    assert any(h.kind == IntentKind.MEMORY for h in hints)


def test_intent_automation():
    hints = classify_intent("open Safari for me")
    assert any(h.kind == IntentKind.AUTOMATION for h in hints)


def test_trivial_hey():
    assert is_trivial_message("hey")


def test_trivial_hearing_check():
    assert is_trivial_message("hi there can you hear me correctly")


def test_turn_engine_skips_memory_for_hey():
    engine = ReasoningTurnEngine()
    out = engine.prepare([{"role": "user", "content": "hey"}])
    user = out[-1]["content"]
    assert "Retrieved memory" not in user
    assert "Intent hints" not in user


def test_turn_engine_injects_system_on_first_turn():
    engine = ReasoningTurnEngine()
    out = engine.prepare([{"role": "user", "content": "explain how sqlite migrations work in this project"}])
    assert out[0]["role"] == "system"
    assert is_omniboard_system_message(out[0]["content"])
    assert "[Intent hints]" in out[-1]["content"]
