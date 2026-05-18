"""Tier A allow-list and voice aliases."""

from app.agents.reasoning.comprehension import comprehend
from app.agents.reasoning.fuzzy_apps import resolve_app_name
from app.core.tier_a import TIER_A_MACOS_APPS, normalize_app_voice_name, tier_a_apps_csv


def test_tier_a_default_csv_includes_core_apps():
    csv = tier_a_apps_csv()
    for name in ("Safari", "Messages", "Calendar", "Photos", "Music", "Freeform"):
        assert name in csv


def test_voice_aliases_resolve():
    monkeypatch_apps = list(TIER_A_MACOS_APPS)
    canonical, conf = resolve_app_name("imessage", allowed=monkeypatch_apps)
    assert canonical == "Messages"
    assert conf >= 0.75

    canonical2, _ = resolve_app_name("apple maps", allowed=monkeypatch_apps)
    assert canonical2 == "Maps"


def test_normalize_app_voice_name():
    assert normalize_app_voice_name("texts") == "Messages"
    assert normalize_app_voice_name("free form") == "Freeform"


def test_comprehend_open_tier_a_app():
    graph = comprehend("open Messages")
    launch = next(t for t in graph.tasks if t.tool == "launch_app")
    assert launch.arguments["app_id"] == "Messages"


def test_comprehend_open_photos():
    graph = comprehend("launch Photos")
    launch = next(t for t in graph.tasks if t.tool == "launch_app")
    assert launch.arguments["app_id"] == "Photos"
