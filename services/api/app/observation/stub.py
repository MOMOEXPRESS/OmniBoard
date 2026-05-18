"""
Observation stub — returns policy-safe metadata for diagnostics endpoints.

WHY separate module: keeps `main.py` and routers thin while we iterate on the
real capture pipeline in later phases.
"""

from __future__ import annotations

from typing import Any, Dict

from app.core.config import get_settings
from app.observation.config import ObservationPolicy


def observation_status() -> Dict[str, Any]:
    """Return a JSON-serializable snapshot — no media, no window metadata."""
    settings = get_settings()
    policy = ObservationPolicy(env_enabled=bool(settings.omniboard_observation_enabled))
    return {
        "enabled": policy.env_enabled,
        "task_mode": bool(settings.omniboard_observation_task_mode),
        "task_mode_detail": (
            "When enabled, capture uses Accessibility + low-rate frames during active tasks "
            "(not continuous screen video to the model)."
        ),
        "capture_interval_sec": int(settings.omniboard_observation_capture_interval_sec),
        "frontmost_poll_sec": int(settings.omniboard_observation_frontmost_poll_sec),
        "implementation": "local_log_stub",
        "detail": policy.implementation_notes,
        "user_toggle_key": policy.user_toggle_key,
        "frontmost_toggle_key": policy.frontmost_toggle_key,
        "transparency": policy.transparency_copy,
        "jsonl_path_configured": bool(str(getattr(settings, "omniboard_observation_jsonl_path", "") or "").strip()),
    }
