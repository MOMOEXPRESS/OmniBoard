"""
Session frame — short-lived memory of what the assistant just did in a conversation.

Used for anaphora (“do that”, “leave a note”) across turns without waiting on Chroma.
"""

from __future__ import annotations

import threading
import time
from dataclasses import dataclass, field
from typing import List, Optional

from app.agents.reasoning.task_graph import PlannedTask, TaskRunResult


@dataclass
class SessionFrame:
    last_search_query: str = ""
    last_app_launched: str = ""
    last_reminder_title: str = ""
    last_note_title: str = ""
    pending_clarification: str = ""
    last_planner: str = ""
    updated_at: float = field(default_factory=time.time)

    def summary_for_prompt(self) -> str:
        lines: List[str] = []
        if self.last_search_query:
            lines.append(f"- Last web search: {self.last_search_query}")
        if self.last_app_launched:
            lines.append(f"- Last app opened: {self.last_app_launched}")
        if self.last_reminder_title:
            lines.append(f"- Last reminder: {self.last_reminder_title}")
        if self.last_note_title:
            lines.append(f"- Last note: {self.last_note_title}")
        if self.pending_clarification:
            lines.append(f"- Awaiting clarification: {self.pending_clarification}")
        return "\n".join(lines)


_store: dict[str, SessionFrame] = {}
_lock = threading.Lock()


def _key(conversation_id: Optional[str]) -> str:
    cid = (conversation_id or "").strip()
    return cid if cid else "_default"


def get_session_frame(conversation_id: Optional[str]) -> SessionFrame:
    key = _key(conversation_id)
    with _lock:
        frame = _store.get(key)
        if frame is None:
            frame = SessionFrame()
            _store[key] = frame
        return frame


def save_session_frame(conversation_id: Optional[str], frame: SessionFrame) -> None:
    frame.updated_at = time.time()
    with _lock:
        _store[_key(conversation_id)] = frame


def clear_session_frame(conversation_id: Optional[str]) -> None:
    with _lock:
        _store.pop(_key(conversation_id), None)


def update_frame_from_results(
    conversation_id: Optional[str],
    tasks: List[PlannedTask],
    results: List[TaskRunResult],
    *,
    planner: str = "",
    clarification: Optional[str] = None,
) -> SessionFrame:
    frame = get_session_frame(conversation_id)
    by_id = {r.task_id: r for r in results}
    if planner:
        frame.last_planner = planner
    if clarification:
        frame.pending_clarification = clarification
    else:
        frame.pending_clarification = ""

    for task in tasks:
        run = by_id.get(task.id)
        if run is None or not run.ok:
            continue
        tool = task.tool
        args = task.arguments or {}
        if tool in ("safari_search", "web_search", "browser_search"):
            q = str(args.get("query") or "").strip()
            if q:
                frame.last_search_query = q
        elif tool in ("launch_app", "launch_installed_app"):
            app = str(args.get("app_id") or args.get("app_name") or "").strip()
            if app:
                frame.last_app_launched = app
        elif tool == "reminders_add":
            t = str(args.get("title") or "").strip()
            if t:
                frame.last_reminder_title = t
        elif tool == "notes_create":
            t = str(args.get("title") or args.get("body") or "").strip()
            if t:
                frame.last_note_title = t[:120]

    save_session_frame(conversation_id, frame)
    return frame
