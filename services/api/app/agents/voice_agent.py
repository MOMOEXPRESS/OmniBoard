"""
Voice specialist — reserved for future streaming STT / wake-word pipelines.

v0.1 keeps transcription in the HTTP router, but the agent exists so the event
bus can route `VOICE_RECEIVED` events later without restructuring folders.
"""

from __future__ import annotations

from typing import Any, Dict

from app.agents.base import BaseAgent


class VoiceAgent(BaseAgent):
    name = "voice"

    async def on_event(self, event_type: str, payload: Dict[str, Any]) -> None:
        return None
