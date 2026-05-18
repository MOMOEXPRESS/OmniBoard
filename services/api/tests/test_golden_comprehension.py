"""P2 — golden phrase comprehension regression tests."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from app.agents.reasoning.comprehension import comprehend, should_run_deterministic
from app.core.config import get_settings

_GOLDEN = Path(__file__).parent / "data" / "golden_comprehension_phrases.json"


@pytest.fixture
def golden_rows():
    return json.loads(_GOLDEN.read_text(encoding="utf-8"))


@pytest.mark.parametrize("row", json.loads(_GOLDEN.read_text(encoding="utf-8")), ids=lambda r: r["text"][:48])
def test_golden_comprehension_phrase(row: dict, monkeypatch):
    if row.get("fuzzy"):
        monkeypatch.setenv("OMNIBOARD_AUTOMATION_ALLOWED_APPS", "Safari,Calculator")
    get_settings.cache_clear()

    graph = comprehend(row["text"])
    expected = set(row["expect_tools"])
    actual = {t.tool for t in graph.tasks}
    assert expected <= actual, f"expected {expected}, got {actual} for {row['text']!r}"

    if graph.tasks:
        assert should_run_deterministic(graph, min_confidence=0.75) or graph.min_confidence >= 0.6
