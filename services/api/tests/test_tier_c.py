"""Tier C — Finder paths and installed-app discovery."""

from pathlib import Path

import pytest

from app.agents.reasoning.comprehension import comprehend
from app.core.config import get_settings
from app.core.tier_c import TIER_C_SHIPPED_TOOLS
from app.services.macos.finder import list_folder, open_in_finder
from app.services.macos.finder_paths import resolve_finder_path
from app.services.macos.installed_apps import resolve_installed_app


def test_tier_c_tool_manifest():
    assert "finder_open_path" in TIER_C_SHIPPED_TOOLS
    assert "launch_installed_app" in TIER_C_SHIPPED_TOOLS


def test_comprehend_open_documents_folder():
    graph = comprehend("open my Documents folder")
    task = next(t for t in graph.tasks if t.tool == "finder_open_path")
    assert task.arguments["path"].lower().startswith("document")


def test_comprehend_list_downloads():
    graph = comprehend("list files in Downloads")
    task = next(t for t in graph.tasks if t.tool == "finder_list")
    assert "download" in task.arguments["path"].lower()


def test_comprehend_list_installed_apps():
    graph = comprehend("show installed apps")
    assert any(t.tool == "list_installed_apps" for t in graph.tasks)


def test_resolve_finder_path_under_root(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path))
    docs = tmp_path / "Documents"
    docs.mkdir()
    monkeypatch.setenv("OMNIBOARD_FINDER_ALLOWED_ROOTS", str(tmp_path))
    get_settings.cache_clear()
    resolved = resolve_finder_path("Documents")
    assert resolved == docs.resolve()


def test_finder_list_and_open(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path))
    work = tmp_path / "Work"
    work.mkdir()
    (work / "readme.txt").write_text("hi", encoding="utf-8")
    (work / "subdir").mkdir()
    monkeypatch.setenv("OMNIBOARD_FINDER_ALLOWED_ROOTS", str(tmp_path))
    get_settings.cache_clear()
    entries = list_folder(path="Work", limit=10)
    names = {e.name for e in entries}
    assert "readme.txt" in names
    assert "subdir" in names
    opened = open_in_finder("Work")
    assert Path(opened) == work.resolve()


@pytest.mark.skipif(
    not Path("/Applications").is_dir(),
    reason="macOS /Applications required",
)
def test_resolve_installed_app_spotify_or_similar():
    installed, conf = resolve_installed_app("Calculator")
    assert installed == "Calculator"
    assert conf >= 0.75
