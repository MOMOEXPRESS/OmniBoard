"""Minimal API smoke tests — no external Ollama dependency for /health and /diagnostics."""

from __future__ import annotations

from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_health() -> None:
    res = client.get("/health")
    assert res.status_code == 200
    assert res.json().get("status") == "ok"


def test_diagnostics() -> None:
    res = client.get("/diagnostics")
    assert res.status_code == 200
    body = res.json()
    assert "ollama" in body
    assert "observation" in body
    assert "background_queue" in body
    assert "observation_rate_per_min_hint" in body


def test_connectors_registry_manifest() -> None:
    res = client.get("/connectors/registry-manifest")
    assert res.status_code == 200
    data = res.json()
    assert data.get("version") == 1
    assert isinstance(data.get("connectors"), list)


def test_voice_wake_placeholder() -> None:
    res = client.post("/voice/wake-check", json={"transcript": "hey omniboard", "chunk_bytes": 1000})
    assert res.status_code == 200
    body = res.json()
    assert body.get("activated") is True
    assert body.get("reason") == "keyword"


def test_memory_recent() -> None:
    res = client.get("/memory/recent?limit=3")
    assert res.status_code == 200
    assert isinstance(res.json(), list)


def test_events_recent() -> None:
    res = client.get("/events/recent")
    assert res.status_code == 200
    assert "items" in res.json()


def test_context_preferences_roundtrip() -> None:
    res = client.post("/context/preferences", json={"key": "pytest_pref", "value": {"hello": "world"}})
    assert res.status_code == 200
    listed = client.get("/context/preferences")
    assert listed.status_code == 200
    keys = {row["key"] for row in listed.json()}
    assert "pytest_pref" in keys
