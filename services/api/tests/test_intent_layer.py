"""Phase 2 — LLM intent JSON → TaskGraph."""

import json

import pytest

from app.agents.reasoning.intent_llm import _parse_json_payload, _plan_from_dict
from app.agents.reasoning.intent_to_graph import intent_plan_to_graph
from app.agents.reasoning.intent_validate import validate_intent_plan
from app.agents.reasoning.intent_planner import plan_graph
from app.agents.reasoning.intent_schema import IntentItem, IntentPlan
from app.core.config import get_settings


def test_parse_json_strips_markdown_fence():
    raw = '```json\n{"intents": [{"tool": "safari_search", "slots": {"query": "Paris weather"}}]}\n```'
    data = _parse_json_payload(raw)
    plan = _plan_from_dict(data, raw_json=raw)
    assert len(plan.intents) == 1
    assert plan.intents[0].tool == "safari_search"


def test_validate_rejects_command_grammar_in_slots():
    plan = IntentPlan(
        intents=[
            IntentItem(
                tool="safari_search",
                slots={"query": "on Safari latest news on Donald Trump"},
                confidence=0.9,
            )
        ]
    )
    out = validate_intent_plan(plan)
    assert out.intents[0].slots["query"] == "latest news on Donald Trump"


def test_validate_rejects_empty_reminder_meta():
    plan = IntentPlan(
        intents=[
            IntentItem(
                tool="reminders_add",
                slots={"title": "add a reminder to buy milk"},
                confidence=0.9,
            )
        ]
    )
    out = validate_intent_plan(plan)
    assert out.intents[0].slots["title"] == "buy milk"


def test_intent_plan_to_graph_multitask():
    plan = validate_intent_plan(
        IntentPlan(
            intents=[
                IntentItem(
                    tool="safari_search",
                    slots={"query": "Donald Trump latest news"},
                    confidence=0.88,
                ),
                IntentItem(
                    tool="reminders_add",
                    slots={"title": "review summary tomorrow"},
                    confidence=0.85,
                ),
            ]
        )
    )
    graph = intent_plan_to_graph(plan, raw_text="search trump and remind me")
    tools = {t.tool for t in graph.tasks}
    assert tools == {"safari_search", "reminders_add"}
    assert graph.planner == "llm"


def test_hybrid_uses_rules_when_confident(monkeypatch):
    import asyncio

    monkeypatch.setenv("OMNIBOARD_COMPREHENSION_MODE", "hybrid")
    monkeypatch.setenv("OMNIBOARD_AUTOMATION_ALLOWED_APPS", "Safari")
    get_settings.cache_clear()
    graph, source = asyncio.run(plan_graph("open Safari"))
    assert source == "rules"
    assert graph is not None
    assert any(t.tool == "launch_app" for t in graph.tasks)


def test_hybrid_llm_fallback(monkeypatch):
    import asyncio

    monkeypatch.setenv("OMNIBOARD_COMPREHENSION_MODE", "hybrid")
    monkeypatch.setenv("OMNIBOARD_COMPREHENSION_MIN_CONFIDENCE", "0.99")
    get_settings.cache_clear()

    fake_json = json.dumps(
        {
            "intents": [
                {
                    "tool": "safari_search",
                    "slots": {"query": "omniboard documentation"},
                    "confidence": 0.99,
                }
            ],
            "clarification": None,
        }
    )

    async def _fake_llm(_user, *, context=None):  # noqa: ARG001
        return _plan_from_dict(json.loads(fake_json), raw_json=fake_json)

    monkeypatch.setattr(
        "app.agents.reasoning.intent_planner.classify_intents_llm",
        _fake_llm,
    )

    graph, source = asyncio.run(plan_graph("uh do the web thing for docs maybe"))
    assert source == "llm"
    assert graph is not None
    assert graph.tasks[0].tool == "safari_search"
    assert "omniboard" in graph.tasks[0].arguments["query"].lower()
