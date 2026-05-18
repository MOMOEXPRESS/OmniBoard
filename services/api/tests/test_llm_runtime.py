"""LLM runtime engine selection."""

from __future__ import annotations

from app.services import llm_runtime


def test_active_engine_name_ollama_explicit(monkeypatch):
    monkeypatch.setenv("OMNIBOARD_INFERENCE_ENGINE", "ollama")
    from app.core.config import get_settings

    get_settings.cache_clear()
    assert llm_runtime.active_engine_name() == "ollama"
    get_settings.cache_clear()


def test_mlx_config_on_intel_falls_back_to_ollama(monkeypatch):
    monkeypatch.setenv("OMNIBOARD_INFERENCE_ENGINE", "mlx")
    from app.core.config import get_settings

    get_settings.cache_clear()
    name = llm_runtime.active_engine_name()
    get_settings.cache_clear()
    # CI may be Linux; Intel Mac and most dev boxes without mlx-lm → ollama
    assert name == "ollama"
