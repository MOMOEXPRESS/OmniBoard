"""
Speech-to-text using faster-whisper (lazy-loaded) with a deterministic stub mode.
"""

from __future__ import annotations

import logging
import threading
from pathlib import Path
from typing import Optional, Tuple

from app.core.config import get_settings

logger = logging.getLogger(__name__)

_model_lock = threading.Lock()
_model = None


def preload_model() -> None:
    """Warm Whisper in a background thread so API startup stays fast."""
    settings = get_settings()
    if settings.omniboard_voice_use_stub:
        return

    def _warm() -> None:
        try:
            with _model_lock:
                global _model
                if _model is None:
                    _load_model()
            logger.info("whisper_model_preloaded model=%s", settings.omniboard_whisper_model)
        except Exception:  # noqa: BLE001
            logger.exception("whisper_preload_failed")

    threading.Thread(target=_warm, name="whisper-preload", daemon=True).start()


def _load_model():
    global _model
    from faster_whisper import WhisperModel

    settings = get_settings()
    _model = WhisperModel(
        settings.omniboard_whisper_model,
        device=settings.omniboard_whisper_device,
        compute_type=settings.omniboard_whisper_compute_type,
    )
    return _model


def transcribe_file(path: Path) -> Tuple[str, Optional[str]]:
    """
    Transcribe a complete audio file. Returns ("", lang) on failure — never error prose for the UI.
    """
    if not path.exists() or path.stat().st_size < 800:
        return "", None

    settings = get_settings()
    if settings.omniboard_voice_use_stub:
        return "hello", "stub"

    try:
        with _model_lock:
            model = _model or _load_model()
        segments, info = model.transcribe(
            str(path),
            beam_size=1,
            best_of=1,
            vad_filter=True,
            condition_on_previous_text=False,
            without_timestamps=True,
        )
        parts = [s.text for s in segments]
        text = "".join(parts).strip()
        lang = getattr(info, "language", None)
        return text, lang
    except Exception:  # noqa: BLE001
        logger.exception("transcribe_failed path=%s size=%s", path, path.stat().st_size if path.exists() else 0)
        return "", None
