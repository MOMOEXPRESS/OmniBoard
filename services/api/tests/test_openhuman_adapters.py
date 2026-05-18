"""Tests for OpenHuman-inspired Python adapters (no Rust sidecar required)."""

from app.integrations.openhuman.memory_chunk import chunk_markdown
from app.integrations.openhuman.tokenjuice import compact_for_llm, html_to_plain


def test_html_to_plain():
    assert html_to_plain("<b>Hi</b> there") == "Hi there"


def test_compact_strips_html():
    assert "hello" in compact_for_llm("<p>hello</p> world")


def test_chunk_markdown_splits_paragraphs():
    body = "a\n\nb\n\nc"
    chunks = chunk_markdown(body, max_chars=5)
    assert len(chunks) >= 2
    assert all(c.text for c in chunks)
