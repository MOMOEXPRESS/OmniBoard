"""
Modular text-to-speech — local-first backends.

Backends:
- macOS `say` + afconvert (zero install on Darwin)
- Piper subprocess (`OMNIBOARD_TTS_BACKEND=piper` or auto when binary + model exist)
"""

from __future__ import annotations

import logging
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import uuid
from abc import ABC, abstractmethod
from pathlib import Path

from app.core.config import get_settings

logger = logging.getLogger(__name__)

_backend_lock = threading.Lock()
_backend_instance: TTSBackend | None = None
_backend_label: str | None = None


class TTSBackend(ABC):
    @abstractmethod
    def synthesize(self, text: str, *, voice: str | None = None) -> Path:
        """Return path to a short-lived audio file (caller may delete)."""


class MacSayBackend(TTSBackend):
    """Uses built-in `say` — zero install on macOS."""

    def synthesize(self, text: str, *, voice: str | None = None) -> Path:
        say = shutil.which("say")
        if not say:
            raise RuntimeError("macOS `say` not found")
        settings = get_settings()
        voice_name = voice or settings.omniboard_tts_voice or "Samantha"
        aiff = Path(tempfile.gettempdir()) / f"omniboard-tts-{uuid.uuid4().hex}.aiff"
        wav = aiff.with_suffix(".wav")
        subprocess.run(
            [say, "-v", voice_name, "-o", str(aiff), text[:4000]],
            check=True,
            timeout=120,
            shell=False,
        )
        afconvert = shutil.which("afconvert")
        if afconvert:
            subprocess.run(
                [afconvert, "-f", "WAVE", "-d", "LEI16", str(aiff), str(wav)],
                check=True,
                timeout=60,
                shell=False,
            )
            aiff.unlink(missing_ok=True)
            return wav
        return aiff


class PiperBackend(TTSBackend):
    """Piper ONNX TTS via subprocess — set OMNIBOARD_PIPER_BIN + OMNIBOARD_PIPER_MODEL."""

    def synthesize(self, text: str, *, voice: str | None = None) -> Path:
        settings = get_settings()
        piper = (
            settings.omniboard_piper_bin
            or os.environ.get("PIPER_BIN")
            or shutil.which("piper")
        )
        if not piper:
            raise RuntimeError(
                "Piper not found — set OMNIBOARD_PIPER_BIN or PIPER_BIN, or install piper on PATH"
            )
        model = settings.omniboard_piper_model or os.environ.get("OMNIBOARD_PIPER_MODEL")
        if not model or not Path(model).is_file():
            raise RuntimeError(
                "Piper model not found — set OMNIBOARD_PIPER_MODEL to a .onnx voice file"
            )
        wav = Path(tempfile.gettempdir()) / f"omniboard-piper-{uuid.uuid4().hex}.wav"
        proc = subprocess.run(
            [
                piper,
                "--model",
                model,
                "--output_file",
                str(wav),
                "--length_scale",
                "1.12",
            ],
            input=text[:4000],
            text=True,
            capture_output=True,
            timeout=120,
            check=False,
        )
        if proc.returncode != 0 or not wav.is_file():
            err = (proc.stderr or proc.stdout or "piper failed").strip()[:400]
            raise RuntimeError(f"Piper synthesis failed: {err}")
        return wav


class StubTTSBackend(TTSBackend):
    def synthesize(self, text: str, *, voice: str | None = None) -> Path:
        raise RuntimeError("TTS stub — enable OMNIBOARD_TTS_ENABLED and configure say or Piper")


def _piper_available() -> bool:
    settings = get_settings()
    piper = (
        settings.omniboard_piper_bin
        or os.environ.get("PIPER_BIN")
        or shutil.which("piper")
    )
    model = settings.omniboard_piper_model or os.environ.get("OMNIBOARD_PIPER_MODEL")
    return bool(piper and model and Path(model).is_file())


def _create_tts_backend() -> tuple[TTSBackend, str]:
    settings = get_settings()
    if not settings.omniboard_tts_enabled:
        return StubTTSBackend(), "stub"

    backend = (settings.omniboard_tts_backend or "auto").strip().lower()
    if backend == "piper" or (backend == "auto" and _piper_available()):
        try:
            return PiperBackend(), "piper"
        except RuntimeError:
            if backend == "piper":
                raise
            logger.warning("Piper configured but unavailable; falling back")

    if sys.platform == "darwin":
        return MacSayBackend(), "say"
    if _piper_available():
        return PiperBackend(), "piper"
    return StubTTSBackend(), "stub"


def get_tts_backend() -> TTSBackend:
    """Process-wide TTS backend (Piper or say) — reused across /voice/speak calls."""
    global _backend_instance, _backend_label
    with _backend_lock:
        if _backend_instance is None:
            _backend_instance, _backend_label = _create_tts_backend()
            logger.info("tts_backend_selected backend=%s", _backend_label)
        return _backend_instance


def tts_backend_name() -> str:
    get_tts_backend()
    return _backend_label or "unknown"


def preload_tts() -> None:
    """Warm TTS in a background thread (Piper first utterance is slow cold)."""
    settings = get_settings()
    if not settings.omniboard_tts_enabled:
        return

    def _warm() -> None:
        try:
            backend = get_tts_backend()
            if isinstance(backend, StubTTSBackend):
                return
            path = backend.synthesize("Ready.")
            path.unlink(missing_ok=True)
            logger.info("tts_preloaded backend=%s", tts_backend_name())
        except Exception:  # noqa: BLE001
            logger.exception("tts_preload_failed")

    threading.Thread(target=_warm, name="tts-preload", daemon=True).start()
