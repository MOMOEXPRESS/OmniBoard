"""
Final validation pass on a TaskGraph — ensure slots are user goals, not command grammar.
"""

from __future__ import annotations

import re
from typing import Optional

from app.agents.reasoning.slot_sanitizer import (
    clean_note_body,
    clean_reminder_title,
    clean_search_query,
    resolve_reminder_anaphora,
)
from app.agents.reasoning.task_graph import PlannedTask, TaskGraph
from app.agents.reasoning.turn_context import TurnContext


def finalize_task_slots(
    task: PlannedTask,
    *,
    segment: str,
    prior_queries: list[str],
    raw_text: str,
    context: Optional[TurnContext],
) -> bool:
    """Sanitize slots in place. Returns False if task should be dropped."""
    if task.tool in ("safari_search", "web_search", "browser_search"):
        q = clean_search_query(str(task.arguments.get("query") or ""))
        if not q or len(q) < 2:
            return False
        task.arguments["query"] = q
        return True

    if task.tool in ("browser_navigate", "browser_read_page"):
        url = str(task.arguments.get("url") or "").strip()
        if not url:
            return False
        task.arguments["url"] = url
        return True

    if task.tool == "reminders_add":
        title = clean_reminder_title(str(task.arguments.get("title") or ""), segment=segment)
        prior_turns = context.prior_user_texts if context else ()
        title = resolve_reminder_anaphora(
            title,
            prior_queries=prior_queries,
            raw_text=raw_text,
            prior_turn_texts=prior_turns,
        )
        if not title:
            return False
        task.arguments["title"] = title
        return True

    if task.tool == "notes_create":
        body = clean_note_body(str(task.arguments.get("body") or ""), segment=segment)
        title = clean_note_body(str(task.arguments.get("title") or ""), segment=segment)
        anaphora = bool(re.search(r"\b(this|that|it)\b", segment or "", re.I)) or bool(
            re.search(r"\b(?:add|put)\s+(?:this|that)\b", segment or "", re.I)
        )
        if body.lower() in {"this", "that", "it"} and anaphora:
            body = ""
        bare_note = bool(
            re.match(
                r"^(?:please\s+)?(?:leave|write|jot|take)\s+(?:a\s+)?note\s*[!?.]*$",
                (segment or "").strip(),
                re.I,
            )
        )
        if not body and (anaphora or bare_note) and prior_queries:
            body = prior_queries[-1]
        if not body and context and context.session_frame and anaphora:
            sf = context.session_frame
            if sf.last_search_query:
                body = sf.last_search_query
            elif sf.last_reminder_title:
                body = sf.last_reminder_title
        if not body and anaphora and context and context.prior_user_texts:
            from app.agents.reasoning.slot_sanitizer import extract_search_queries_from_text

            for text in reversed(context.prior_user_texts):
                found = extract_search_queries_from_text(text)
                if found:
                    body = found[-1]
                    break
        if not body and not title:
            return False
        if not title and body:
            title = body[:80] + ("…" if len(body) > 80 else "")
        if not body:
            body = title
        seg_clean = (segment or "").strip().lower()
        if title.lower() == seg_clean or " in notes" in title.lower():
            title = body[:80] + ("…" if len(body) > 80 else "")
        task.arguments["title"] = title
        task.arguments["body"] = body
        return True

    if task.tool == "calendar_create_event":
        title = clean_note_body(str(task.arguments.get("title") or ""), segment=segment)
        if not title:
            return False
        task.arguments["title"] = title
        return True

    if task.tool == "mail_compose":
        subj = str(task.arguments.get("subject") or "").strip()
        if subj:
            task.arguments["subject"] = clean_note_body(subj, segment=segment)
        to = str(task.arguments.get("to") or "").strip()
        if to:
            task.arguments["to"] = to
        return True

    if task.tool == "notes_append":
        body = clean_note_body(str(task.arguments.get("body") or ""), segment=segment)
        title = clean_note_body(str(task.arguments.get("title") or ""), segment=segment)
        if not body:
            return False
        task.arguments["body"] = body
        if title:
            task.arguments["title"] = title
        return True

    if task.tool == "messages_open_chat":
        buddy = str(task.arguments.get("buddy") or "").strip()
        if not buddy:
            return False
        task.arguments["buddy"] = buddy
        return True

    if task.tool in ("finder_open_path", "finder_list"):
        path = str(task.arguments.get("path") or "").strip()
        if not path:
            return False
        task.arguments["path"] = path
        return True

    if task.tool == "launch_installed_app":
        name = str(task.arguments.get("app_name") or "").strip()
        if not name:
            return False
        task.arguments["app_name"] = name
        return True

    if task.tool == "contacts_search":
        q = str(task.arguments.get("query") or "").strip()
        q = clean_search_query(q) if q else q
        if not q:
            return False
        task.arguments["query"] = q
        return True

    if task.tool == "maps_open":
        q = str(task.arguments.get("query") or "").strip()
        if not q:
            return False
        task.arguments["query"] = q
        return True

    return True


def finalize_graph(graph: TaskGraph, *, context: Optional[TurnContext] = None) -> TaskGraph:
    """Apply slot hygiene to every planned task; drop invalid tasks."""
    prior_queries: list[str] = []
    if context:
        prior_queries.extend(context.prior_search_queries())

    kept: list[PlannedTask] = []
    for task in graph.tasks:
        seg = task.segment_text or graph.raw_text
        if task.tool in ("safari_search", "web_search", "browser_search"):
            q = clean_search_query(str(task.arguments.get("query") or ""))
            if q:
                prior_queries.append(q)
        if finalize_task_slots(
            task,
            segment=seg,
            prior_queries=prior_queries,
            raw_text=graph.raw_text,
            context=context,
        ):
            kept.append(task)

    graph.tasks = kept
    return graph
