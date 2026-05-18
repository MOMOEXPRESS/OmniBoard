"""Voice live-session behavior."""

from pathlib import Path

from app.services import voice_service


def test_transcribe_empty_on_tiny_file(tmp_path: Path, monkeypatch):
    monkeypatch.setenv("OMNIBOARD_VOICE_USE_STUB", "true")
    tiny = tmp_path / "tiny.webm"
    tiny.write_bytes(b"x" * 10)
    text, lang = voice_service.transcribe_file(tiny)
    assert text == ""
    assert lang is None
