"""
Phase 2 — one fast LLM call to classify intents and fill slots as JSON.
"""

from __future__ import annotations

import json
import logging
import re
import uuid
from typing import Any, Dict, List, Optional

from app.agents.reasoning.intent_schema import INTENT_TOOLS, IntentItem, IntentPlan
from app.core.tier_a import TIER_A_MACOS_APPS
from app.agents.reasoning.intent_validate import validate_intent_plan
from app.agents.reasoning.turn_context import TurnContext
from app.agents.tools.fast_actions import extract_raw_user_text
from app.core.config import get_settings
from app.services import llm_runtime

logger = logging.getLogger(__name__)

_JSON_BLOCK = re.compile(r"```(?:json)?\s*([\s\S]*?)```", re.I)
_JSON_OBJECT = re.compile(r"\{[\s\S]*\}")

_SYSTEM = """You are an intent classifier for a macOS voice assistant.
Given the user message, output ONLY valid JSON (no markdown, no explanation) with this shape:
{
  "intents": [
    {"tool": "<tool_name>", "slots": {<arguments>}, "confidence": 0.0-1.0}
  ],
  "clarification": null
}

Rules:
- Slots must be the USER'S GOAL, never the instruction. BAD query: "on Safari latest news". GOOD query: "Donald Trump latest news".
- BAD reminder title: "add a reminder to call mom". GOOD title: "call mom".
- BAD note body: "leave a note about meeting". GOOD body: "meeting prep for Monday".
- Resolve "this/that/it" using prior turns when provided.
- Use multiple intents for compound requests (search + reminder + note).
- If truly ambiguous, set clarification to one short question and intents to [].

Allowed tools and slots:
- launch_app: app_id (e.g. Safari, Notes, Reminders)
- safari_search: query
- safari_open_url: url
- safari_read_page: {}
- reminders_add: title, due_iso (optional ISO datetime)
- reminders_list: {}
- notes_create: title, body
- notes_append: title, body
- calendar_list_events: range_hint (today|tomorrow|week)
- calendar_create_event: title, start_iso (optional)
- mail_unread_count: {}
- mail_list_recent: limit (optional)
- mail_compose: to, subject, body (draft only — never send)
- messages_open_chat: buddy (open chat only — never auto-send)
- finder_open_path: path (Documents, Downloads, Documents/Projects)
- finder_list: path, limit
- list_installed_apps: limit
- launch_installed_app: app_name (from /Applications — not the Tier A allow-list)
- web_search: query (auto: Playwright or Safari)
- browser_search: query
- browser_navigate: url
- browser_read_page: url
- gmail_open_web: {}
- contacts_search: query
- maps_open: query
- maps_directions: destination
"""


def intent_model_name() -> Optional[str]:
    settings = get_settings()
    for candidate in (
        settings.omniboard_intent_model,
        settings.omniboard_fast_model,
        settings.omniboard_default_model,
    ):
        name = (candidate or "").strip()
        if name:
            return name
    return None


def _parse_json_payload(text: str) -> Dict[str, Any]:
    raw = (text or "").strip()
    if not raw:
        raise ValueError("empty_llm_response")
    block = _JSON_BLOCK.search(raw)
    if block:
        raw = block.group(1).strip()
    else:
        m = _JSON_OBJECT.search(raw)
        if m:
            raw = m.group(0)
    return json.loads(raw)


def _plan_from_dict(data: Dict[str, Any], *, raw_json: str) -> IntentPlan:
    intents_raw = data.get("intents") or data.get("tasks") or []
    if not isinstance(intents_raw, list):
        intents_raw = []
    items: List[IntentItem] = []
    for row in intents_raw:
        if not isinstance(row, dict):
            continue
        tool = str(row.get("tool") or row.get("name") or "").strip()
        slots = row.get("slots") or row.get("arguments") or {}
        if not isinstance(slots, dict):
            slots = {}
        try:
            conf = float(row.get("confidence", 0.75))
        except (TypeError, ValueError):
            conf = 0.75
        if tool:
            items.append(IntentItem(tool=tool, slots=slots, confidence=conf))
    clarification = data.get("clarification")
    if clarification is not None:
        clarification = str(clarification).strip() or None
    return IntentPlan(intents=items, clarification=clarification, raw_json=raw_json)


def _build_user_prompt(user_text: str, context: Optional[TurnContext]) -> str:
    lines = [f"Current user message:\n{user_text.strip()}"]
    if context and context.prior_user_texts:
        lines.append("\nPrior user turns (oldest first):")
        for i, t in enumerate(context.prior_user_texts, 1):
            lines.append(f"{i}. {t}")
    if context:
        block = context.frame_prompt_block()
        if block:
            lines.append(block)
    lines.append(
        "\nSlots must be user goals only — never instruction text "
        '(e.g. not "add a reminder to", not "on Safari").'
    )
    lines.append(f"\nAllowed tool names: {', '.join(sorted(INTENT_TOOLS))}")
    lines.append(f"Tier A apps (launch_app): {', '.join(TIER_A_MACOS_APPS)}")
    return "\n".join(lines)


async def classify_intents_llm(
    user_text: str,
    *,
    context: Optional[TurnContext] = None,
) -> Optional[IntentPlan]:
    """Return validated intent plan, or None if LLM unavailable / parse failed."""
    raw = extract_raw_user_text(user_text).strip()
    if not raw:
        return None
    model = intent_model_name()
    messages = [
        {"role": "system", "content": _SYSTEM},
        {"role": "user", "content": _build_user_prompt(raw, context)},
    ]
    try:
        text = await llm_runtime.chat_complete(messages, model=model)
    except Exception as exc:  # noqa: BLE001
        logger.warning("intent_llm_call_failed err=%s", exc)
        return None
    try:
        data = _parse_json_payload(text)
        plan = _plan_from_dict(data, raw_json=text)
    except (json.JSONDecodeError, ValueError) as exc:
        logger.info("intent_llm_parse_failed err=%s excerpt=%s", exc, text[:200])
        return None
    return validate_intent_plan(plan)
