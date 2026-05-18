"""Typed knobs for observation logging (env + runtime toggles layered in `log.py`)."""

from __future__ import annotations

from pydantic import BaseModel, Field


class ObservationPolicy(BaseModel):
    """Documented policy object for diagnostics — not secrets."""

    env_enabled: bool = Field(description="OMNIBOARD_OBSERVATION_ENABLED")
    user_toggle_key: str = Field(default="feature.observation")
    frontmost_toggle_key: str = Field(default="observation.frontmost_app")
    captures_private_metadata: bool = Field(default=False)
    transparency_copy: str = Field(
        default=(
            "Observation writes synthetic events to your local SQLite database (and optional JSONL). "
            "When the separate “frontmost app” toggle is on, the API may poll the **active application name only** "
            "via a short `osascript` call — never window titles or keystrokes."
        )
    )
    implementation_notes: str = Field(
        default="macOS window tracking requires a future native module + explicit consent."
    )
