"""
Ollama tool-calling loop — understand → act → reply.
"""

from __future__ import annotations

import asyncio
import json
import logging
import re
from dataclasses import dataclass
from typing import Any, AsyncIterator, Dict, List, Optional

from app.agents.reasoning.aggregator import aggregate_reply, line_for_result
from app.agents.reasoning.slot_sanitizer import clean_search_query
from app.agents.reasoning.fast_path import is_action_request, is_trivial_message
from app.agents.reasoning.task_graph import PlannedTask, TaskRunResult
from app.agents.reasoning.fuzzy_apps import extract_app_phrase, resolve_app_name
from app.services.macos.installed_apps import resolve_installed_app
from app.agents.tools.fast_actions import extract_raw_user_text, try_fast_macos_reply
from app.agents.tools.executor import ToolExecutionError, execute_tool
from app.agents.tools.registry import OLLAMA_TOOL_DEFINITIONS
from app.events.ui_emit import emit_ui_status
from app.services import llm_runtime

logger = logging.getLogger(__name__)

MAX_TOOL_ITERATIONS = 3

_TOOLS_SYSTEM_APPENDIX = """

## Tools (Omniboard)

You have tools to act on the user's Mac. Rules:
- Use `launch_app` only for apps on the allow-list (`list_allowed_apps`) or named clearly by the user.
- Call a tool instead of claiming you opened an app.
- After tool results, reply briefly in plain language.
- If a tool returns `"ok": false`, explain the error (e.g. add the app to OMNIBOARD_AUTOMATION_ALLOWED_APPS).
"""

_OPEN_APP_RE = re.compile(
    r"^\s*(?:please\s+)?(?:open|launch|start)\s+(?:the\s+)?(?P<app>[A-Za-z][A-Za-z0-9\s]{0,40})(?:\s+app)?\s*[!?.]*\s*$",
    re.I,
)

_SEARCH_RE = re.compile(
    r"^\s*(?:please\s+)?(?:search(?:\s+for)?|google|look\s+up)\s+(?P<query>.+?)\s*[!?.]*\s*$",
    re.I,
)

_FAST_CANNED_TOOLS = frozenset(
    {
        "launch_app",
        "safari_search",
        "safari_open_url",
        "maps_open",
        "maps_directions",
        "list_allowed_apps",
        "get_frontmost_app",
        "calendar_list_events",
        "reminders_list",
        "reminders_add",
        "notes_create",
        "contacts_search",
        "browser_navigate",
    }
)


@dataclass
class ToolStep:
    tool: str
    arguments: dict[str, Any]
    result: str


def _last_user_text(messages: List[Dict[str, Any]]) -> str:
    for m in reversed(messages):
        if m.get("role") == "user":
            return extract_raw_user_text(m.get("content") or "")
    return ""


def _append_tools_system(messages: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    out = [dict(m) for m in messages]
    appendix = _TOOLS_SYSTEM_APPENDIX.strip()
    if not out:
        return [{"role": "system", "content": appendix}]
    if out[0].get("role") == "system":
        out[0] = {"role": "system", "content": (out[0].get("content") or "") + _TOOLS_SYSTEM_APPENDIX}
    else:
        out.insert(0, {"role": "system", "content": appendix})
    return out


async def _try_regex_launch(user_text: str) -> Optional[ToolStep]:
    m = _OPEN_APP_RE.match(user_text)
    app = m.group("app").strip() if m else (extract_app_phrase(user_text) or "").strip()
    if not app:
        return None
    canonical, _ = resolve_app_name(app)
    if canonical:
        tool_name = "launch_app"
        args = {"app_id": canonical}
    else:
        installed, _ = resolve_installed_app(app)
        if installed:
            tool_name = "launch_installed_app"
            args = {"app_name": installed}
        else:
            tool_name = "launch_app"
            args = {"app_id": app}
    try:
        result = await asyncio.to_thread(execute_tool, tool_name, args)
    except ToolExecutionError as exc:
        result = json.dumps({"ok": False, "error": str(exc)})
    return ToolStep(tool=tool_name, arguments=args, result=result)


async def _try_regex_search(user_text: str) -> Optional[ToolStep]:
    m = _SEARCH_RE.match(user_text)
    if not m:
        return None
    query = clean_search_query(m.group("query").strip())
    if len(query) < 2:
        return None
    args = {"query": query, "read_results": False}
    try:
        result = await asyncio.to_thread(execute_tool, "safari_search", args)
    except ToolExecutionError as exc:
        result = json.dumps({"ok": False, "error": str(exc)})
    return ToolStep(tool="safari_search", arguments=args, result=result)


def _tool_step_to_run_result(step: ToolStep) -> TaskRunResult:
    try:
        payload = json.loads(step.result)
    except json.JSONDecodeError:
        payload = {}
    return TaskRunResult(
        task_id=step.tool,
        tool=step.tool,
        ok=bool(payload.get("ok")),
        detail=str(payload.get("summary") or payload.get("detail") or ""),
        error=str(payload.get("error") or ""),
        raw_json=step.result,
    )


def _parse_tool_arguments(raw: Any) -> dict[str, Any]:
    if raw is None:
        return {}
    if isinstance(raw, dict):
        return raw
    if isinstance(raw, str):
        return json.loads(raw) if raw.strip() else {}
    return {}


def _assistant_tool_message(step: ToolStep) -> List[Dict[str, Any]]:
    return [
        {
            "role": "assistant",
            "content": "",
            "tool_calls": [
                {"function": {"name": step.tool, "arguments": step.arguments}},
            ],
        },
        {"role": "tool", "content": step.result},
    ]


class AgentToolLoop:
    """Runs tool iterations then streams the final assistant reply."""

    def __init__(self, bus=None) -> None:
        self._bus = bus

    async def run_tool_phase(
        self,
        messages: List[Dict[str, str]],
        *,
        model: Optional[str],
    ) -> tuple[List[Dict[str, Any]], list[ToolStep]]:
        user_text = _last_user_text(messages)
        if is_trivial_message(user_text) and not is_action_request(user_text):
            return [dict(m) for m in messages], []

        working = _append_tools_system([dict(m) for m in messages])
        steps: list[ToolStep] = []

        if self._bus is not None:
            await emit_ui_status(self._bus, "Checking what to do…", phase="thinking")

        direct = await _try_regex_launch(user_text) or await _try_regex_search(user_text)
        if direct:
            steps.append(direct)
            working.extend(_assistant_tool_message(direct))
        else:
            for _ in range(MAX_TOOL_ITERATIONS):
                data = await llm_runtime.chat_round(
                    working, model=model, tools=OLLAMA_TOOL_DEFINITIONS
                )
                msg = data.get("message") or {}
                tool_calls = msg.get("tool_calls") or []
                if not tool_calls:
                    if msg.get("content"):
                        working.append(msg)
                    break
                working.append(msg)
                for tc in tool_calls:
                    fn = tc.get("function") or {}
                    name = fn.get("name") or ""
                    try:
                        args = _parse_tool_arguments(fn.get("arguments"))
                    except json.JSONDecodeError:
                        args = {}
                    if self._bus is not None:
                        await emit_ui_status(self._bus, f"Running {name}…", phase="working")
                    try:
                        result = await asyncio.to_thread(execute_tool, name, args)
                    except ToolExecutionError as exc:
                        result = json.dumps({"ok": False, "error": str(exc)})
                    steps.append(ToolStep(tool=name, arguments=args, result=result))
                    working.append({"role": "tool", "content": result})

        return working, steps

    def _aggregate_tool_steps(self, steps: list[ToolStep]) -> str:
        """Truthful per-tool lines from JSON results — avoids LLM claiming failure after ok tools."""
        tasks: list[PlannedTask] = []
        results: list[TaskRunResult] = []
        for i, step in enumerate(steps):
            tid = f"step{i}"
            tasks.append(
                PlannedTask(
                    id=tid,
                    segment_text="",
                    intent=step.tool,
                    tool=step.tool,
                    arguments=step.arguments,
                )
            )
            run = _tool_step_to_run_result(step)
            run.task_id = tid
            results.append(run)
        return aggregate_reply(tasks, results)

    def _reply_from_fast_tool_steps(self, steps: list[ToolStep]) -> Optional[str]:
        """Deterministic reply for fast tools — skip a second LLM pass."""
        if not steps or not all(s.tool in _FAST_CANNED_TOOLS for s in steps):
            return None
        lines: list[str] = []
        for step in steps:
            task = PlannedTask(
                id=step.tool,
                segment_text="",
                intent=step.tool,
                tool=step.tool,
                arguments=step.arguments,
            )
            lines.append(line_for_result(task, _tool_step_to_run_result(step)))
        return "\n".join(lines) if lines else None

    async def stream_with_tools(
        self,
        messages: List[Dict[str, str]],
        *,
        model: Optional[str],
    ) -> AsyncIterator[str]:
        user_text = _last_user_text(messages)
        instant = await asyncio.to_thread(try_fast_macos_reply, user_text)
        if instant is not None:
            yield instant
            return

        working, steps = await self.run_tool_phase(messages, model=model)

        canned = self._reply_from_fast_tool_steps(steps)
        if canned is not None:
            yield canned
            return

        if steps:
            yield self._aggregate_tool_steps(steps)
            return

        working.append(
            {
                "role": "system",
                "content": (
                    "Reply using ONLY the tool results above. "
                    "If launch_app returned ok:false, say it failed — never claim success."
                ),
            }
        )
        if self._bus is not None:
            await emit_ui_status(self._bus, "Composing reply…", phase="thinking")
        async for piece in llm_runtime.chat_stream(working, model=model):
            yield piece
