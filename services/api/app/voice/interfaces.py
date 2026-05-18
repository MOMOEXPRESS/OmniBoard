"""
Voice capture abstractions — placeholder wake/VAD and streaming-friendly hooks.

Real always-on wake word + `webrtcvad` belong behind future native modules; this
package defines stable interfaces for incremental integration.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from pathlib import Path
from typing import Optional, Protocol, Tuple


class WakeWordEngine(ABC):
    """Future hook for on-device wake word; today use push-to-talk only."""

    @abstractmethod
    async def wait_for_activation(self) -> bool:
        raise NotImplementedError


class PlaceholderWakeWord(WakeWordEngine):
    """No-op wake engine — returns False immediately (push-to-talk required)."""

    async def wait_for_activation(self) -> bool:
        return False


class ModularWakePlaceholder:
    """
    Keyword-in-transcript gate **or** coarse energy proxy (upload size).

    This deliberately avoids claiming on-device wake word DSP (no Porcupine).
    """

    def __init__(self, keyword: str = "omniboard", energy_threshold_bytes: int = 48_000) -> None:
        self.keyword = keyword.lower()
        self.energy_threshold_bytes = max(1024, int(energy_threshold_bytes))

    def evaluate(self, transcript: str, chunk_bytes: int) -> tuple[bool, str]:
        text = (transcript or "").lower()
        if self.keyword and self.keyword in text:
            return True, "keyword"
        if chunk_bytes >= self.energy_threshold_bytes:
            return True, "energy_gate"
        return False, "none"


class PushToTalkFallback:
    """Explicit user gesture path — paired with UI toggle + visible indicator."""

    def __init__(self, wake: WakeWordEngine | None = None) -> None:
        self.wake = wake or PlaceholderWakeWord()


class StreamingTranscriber(Protocol):
    """Transcribe timed audio slices; implementations wrap faster-whisper or stub."""

    def transcribe_path(self, path: Path) -> Tuple[str, Optional[str]]:
        ...


class SpeechStreamPipeline:
    """Bundles push-to-talk policy with a transcriber implementation."""

    def __init__(self, transcriber: StreamingTranscriber, ptt: PushToTalkFallback | None = None) -> None:
        self.transcriber = transcriber
        self.ptt = ptt or PushToTalkFallback()


class VoiceServiceTranscriberAdapter:
    """Adapts `app.services.voice_service.transcribe_file` to `StreamingTranscriber`."""

    def transcribe_path(self, path: Path) -> Tuple[str, Optional[str]]:
        from app.services import voice_service

        return voice_service.transcribe_file(path)
