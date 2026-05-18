"""Tier D — web search and Playwright browser tools."""

from unittest.mock import patch

from app.agents.reasoning.comprehension import comprehend
from app.agents.reasoning.slot_sanitizer import clean_search_query
from app.core.tier_d import TIER_D_SHIPPED_TOOLS
from app.services.web_search import pick_search_backend


def test_tier_d_tool_manifest():
    assert "web_search" in TIER_D_SHIPPED_TOOLS
    assert "browser_navigate" in TIER_D_SHIPPED_TOOLS
    assert "gmail_open_web" in TIER_D_SHIPPED_TOOLS


def test_clean_search_query_strips_web_channel():
    assert clean_search_query("on the web latest AI news") == "latest AI news"


def test_comprehend_web_search_explicit():
    graph = comprehend("search the web for climate summit 2026")
    task = next(t for t in graph.tasks if t.tool == "web_search")
    assert "climate" in task.arguments["query"].lower()


def test_comprehend_google_without_safari():
    graph = comprehend("google omniboard voice assistant")
    task = next(t for t in graph.tasks if t.tool == "web_search")
    assert "omniboard" in task.arguments["query"].lower()


def test_comprehend_safari_still_wins_with_channel():
    graph = comprehend("search for cats on safari")
    assert any(t.tool == "safari_search" for t in graph.tasks)
    assert not any(t.tool == "web_search" for t in graph.tasks)


def test_comprehend_gmail_open_web():
    graph = comprehend("open my gmail in the browser")
    assert any(t.tool == "gmail_open_web" for t in graph.tasks)


def test_comprehend_browser_navigate():
    graph = comprehend("open https://example.com in the browser")
    task = next(t for t in graph.tasks if t.tool == "browser_navigate")
    assert "example.com" in task.arguments["url"]


def test_pick_search_backend_auto_without_playwright(monkeypatch):
    monkeypatch.setenv("OMNIBOARD_WEB_SEARCH_ENGINE", "auto")
    from app.core.config import get_settings

    get_settings.cache_clear()
    with patch("app.services.web_search.playwright_browser.playwright_available", return_value=False):
        with patch("app.services.web_search.sys.platform", "darwin"):
            assert pick_search_backend() == "safari"
