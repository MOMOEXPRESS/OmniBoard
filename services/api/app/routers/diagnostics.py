"""
Diagnostics endpoint — safe, non-secret operational snapshot.

WHY: the UI and support workflows need a single place to answer "is Ollama up?"
without dumping environment variables or connection strings with credentials.
"""

from __future__ import annotations

import logging
from datetime import datetime, timedelta
from typing import Any, Dict

import httpx
from fastapi import APIRouter, Request
from sqlalchemy import func, select

from app.core.config import get_settings
from app.core.tier_a import TIER_A_MACOS_APPS, TIER_A_SHIPPED_TOOLS
from app.core.tier_b import TIER_B_SHIPPED_TOOLS
from app.core.tier_c import TIER_C_SHIPPED_TOOLS
from app.core.tier_d import TIER_D_ALLOWED_HOST_SUFFIXES, TIER_D_SHIPPED_TOOLS
from app.agents.tools import playwright_browser
from app.db.session import SessionLocal
from app.models.observation_event_model import ObservationEvent
from app.observation.stub import observation_status
from app.connectors.plugins.lifecycle import get_plugin_lifecycle
from app.core.platform import inference_platform_label, is_apple_silicon, is_intel_mac
from app.services import llm_runtime, mlx_lm_service
from app.voice.tts import tts_backend_name

router = APIRouter(prefix="/diagnostics", tags=["diagnostics"])
logger = logging.getLogger(__name__)


@router.get("")
async def diagnostics(request: Request) -> Dict[str, Any]:
    settings = get_settings()
    ollama_reachable = False
    ollama_error: str | None = None
    try:
        base = settings.effective_ollama_host
        async with httpx.AsyncClient(timeout=2.0) as client:
            resp = await client.get(f"{base}/api/tags")
            ollama_reachable = resp.status_code == 200
            if not ollama_reachable:
                ollama_error = f"http_{resp.status_code}"
    except Exception as exc:  # noqa: BLE001 — diagnostics must never 500
        ollama_reachable = False
        ollama_error = type(exc).__name__

    plugins = get_plugin_lifecycle().describe()

    bg = getattr(request.app.state, "background", None)
    queue_snapshot = bg.snapshot() if bg is not None else []
    queue_depth = len(queue_snapshot)

    observation_rate: Dict[str, Any] = {"window_min": 5, "count": 0}
    try:
        db = SessionLocal()
        try:
            since = datetime.utcnow() - timedelta(minutes=5)
            cnt = db.execute(
                select(func.count()).select_from(ObservationEvent).where(ObservationEvent.created_at >= since)
            ).scalar_one()
            observation_rate["count"] = int(cnt or 0)
        finally:
            db.close()
    except Exception as exc:  # noqa: BLE001
        observation_rate = {"window_min": 5, "error": type(exc).__name__}
        logger.debug("diagnostics_observation_rate_failed", exc_info=exc)

    allowed_apps = settings.allowed_app_ids
    allowed_cmds = settings.allowed_command_names

    return {
        "api": {"version": "0.1.0", "title": "Omniboard Core API"},
        "capabilities": {
            "agent_tools_enabled": settings.omniboard_agent_tools_enabled,
            "reasoning_enabled": settings.omniboard_reasoning_enabled,
            "comprehension_enabled": settings.omniboard_comprehension_enabled,
            "comprehension_mode": settings.omniboard_comprehension_mode,
            "comprehension_min_confidence": settings.omniboard_comprehension_min_confidence,
            "comprehension_context_turns": settings.omniboard_comprehension_context_turns,
            "intent_model": (settings.omniboard_intent_model or settings.omniboard_fast_model or "").strip()
            or None,
            "tools": list(TIER_A_SHIPPED_TOOLS)
            + list(TIER_B_SHIPPED_TOOLS)
            + list(TIER_C_SHIPPED_TOOLS)
            + list(TIER_D_SHIPPED_TOOLS),
            "tier_a": {
                "apps": list(TIER_A_MACOS_APPS),
                "shipped_tools": list(TIER_A_SHIPPED_TOOLS),
                "launch": "launch_app — open any Tier A app by voice name or alias",
                "search": "safari_search — web search in Safari (not in-app Google)",
                "reminders": "reminders_add, reminders_list",
                "notes": "notes_create",
                "calendar": "calendar_list_events (read only)",
                "contacts": "contacts_search",
                "maps": "maps_open, maps_directions",
            },
            "macos_services": {
                "calendar": "calendar_list_events (AppleScript → Calendar.app)",
                "maps": "maps_open, maps_directions (URL schemes)",
                "contacts": "contacts_search (AppleScript → Contacts)",
                "reminders": "reminders_list, reminders_add (AppleScript → Reminders)",
                "notes": "notes_create, notes_append (AppleScript → Notes)",
                "mail": "mail_unread_count, mail_list_recent, mail_compose (AppleScript → Mail)",
                "messages": "messages_open_chat (Messages.app — open only)",
                "calendar_write": "calendar_create_event (AppleScript → Calendar)",
            },
            "tier_b": {
                "shipped_tools": list(TIER_B_SHIPPED_TOOLS),
                "notes": "notes_append",
                "calendar": "calendar_create_event",
                "mail": "mail_unread_count, mail_list_recent, mail_compose",
                "messages": "messages_open_chat",
            },
            "tier_c": {
                "shipped_tools": list(TIER_C_SHIPPED_TOOLS),
                "finder_roots": [str(p) for p in settings.finder_allowed_roots_resolved],
                "finder": "finder_open_path, finder_list",
                "apps": "list_installed_apps, launch_installed_app (/Applications scan)",
            },
            "tier_d": {
                "shipped_tools": list(TIER_D_SHIPPED_TOOLS),
                "web_search_engine": settings.omniboard_web_search_engine,
                "playwright_installed": playwright_browser.playwright_available(),
                "search": "web_search (auto), browser_search, safari_search (Tier A)",
                "browser": "browser_navigate, browser_read_page",
                "gmail": "gmail_open_web (browser); local inbox = Tier B mail_*",
                "suggested_hosts": list(TIER_D_ALLOWED_HOST_SUFFIXES),
            },
            "automation_allowed_apps": allowed_apps,
            "automation_allowed_apps_count": len(allowed_apps),
            "automation_allowed_commands": allowed_cmds,
            "fast_paths": [
                "open <App> / launch <App>",
                "search for <query> / google <query>",
                "what's on my calendar today|tomorrow",
            ],
            "restrictions": [
                "Apps must be listed in OMNIBOARD_AUTOMATION_ALLOWED_APPS",
                "Shell commands must be in OMNIBOARD_AUTOMATION_ALLOWED_COMMANDS",
                "Files API is sandboxed to OMNIBOARD_FILES_WORKSPACE",
                "Finder tools are sandboxed to OMNIBOARD_FINDER_ALLOWED_ROOTS",
                "launch_installed_app only opens .app bundles under /Applications",
                "Tier D web_search: OMNIBOARD_WEB_SEARCH_ENGINE=auto|safari|browser",
                "Playwright: pip install playwright && playwright install chromium",
                "Connectors require feature.connectors_master + per-connector permission",
            ],
        },
        "inference": {
            "platform": inference_platform_label(),
            "apple_silicon": is_apple_silicon(),
            "intel_mac": is_intel_mac(),
            "configured_engine": settings.omniboard_inference_engine,
            "active_engine": llm_runtime.active_engine_name(),
            "fallback_reason": llm_runtime.inference_fallback_reason(),
            "mlx": {
                "supported_on_host": is_apple_silicon(),
                "package_installed": mlx_lm_service.mlx_available(),
                "model": settings.omniboard_mlx_model,
                "max_tokens": settings.omniboard_mlx_max_tokens,
                "use_ollama_tool_rounds": settings.omniboard_mlx_use_ollama_tool_rounds,
            },
            "ollama_default_model": settings.omniboard_default_model,
            "fast_model": (settings.omniboard_fast_model or "").strip() or None,
        },
        "voice": {
            "tts_enabled": settings.omniboard_tts_enabled,
            "tts_backend": tts_backend_name() if settings.omniboard_tts_enabled else None,
            "tts_configured": settings.omniboard_tts_backend,
        },
        "ollama": {
            "host": settings.ollama_host,
            "effective_host": settings.effective_ollama_host,
            "remote_url": (settings.omniboard_inference_remote_url or "").strip() or None,
            "reachable": ollama_reachable,
            "error": ollama_error,
            "fallback_only": llm_runtime.active_engine_name() == "mlx",
        },
        "observation": observation_status(),
        "observation_rate_per_min_hint": observation_rate,
        "background_queue": {"depth": queue_depth, "tasks": queue_snapshot},
        "integration_plugins": plugins,
        "ollama_retries": {
            "max": settings.omniboard_ollama_max_retries,
            "backoff_sec": settings.omniboard_ollama_retry_backoff_sec,
        },
    }
