"""
Build user-facing replies from tool results (no LLM required).
"""

from __future__ import annotations

import json
from typing import List

from app.agents.reasoning.task_graph import PlannedTask, TaskRunResult


def _parse(payload: str) -> dict:
    try:
        return json.loads(payload)
    except json.JSONDecodeError:
        return {}


def line_for_result(task: PlannedTask, run: TaskRunResult) -> str:
    payload = _parse(run.raw_json)
    tool = run.tool

    if tool == "launch_app":
        app = task.arguments.get("app_id", "the app")
        if run.ok:
            return f"Opened {app}."
        err = run.error or payload.get("error") or "not on your allow-list or not installed"
        return f"Couldn't open {app}: {err}"

    if tool == "reminders_add":
        title = task.arguments.get("title", "reminder")
        if run.ok:
            detail = run.detail or payload.get("detail") or ""
            return detail if detail else f"Added reminder {title!r}."
        return f"Couldn't add reminder {title!r}: {run.error or payload.get('error', 'failed')}"

    if tool == "notes_create":
        title = task.arguments.get("title", "note")
        if run.ok:
            detail = run.detail or payload.get("detail") or ""
            return detail if detail else f"Added note {title!r} in Notes."
        return f"Couldn't create note: {run.error or payload.get('error', 'failed')}"

    if tool == "calendar_list_events":
        if run.ok:
            summary = payload.get("summary")
            if summary:
                return str(summary)
            return "No calendar events in that range."
        return f"Couldn't read Calendar: {run.error or payload.get('error', 'failed')}"

    if tool == "calendar_create_event":
        title = task.arguments.get("title", "event")
        if run.ok:
            return run.detail or payload.get("detail") or f"Created event {title!r}."
        return f"Couldn't create calendar event: {run.error or payload.get('error', 'failed')}"

    if tool == "mail_unread_count":
        if run.ok:
            return str(payload.get("summary") or run.detail or "Checked Mail.")
        return f"Couldn't read Mail: {run.error or payload.get('error', 'failed')}"

    if tool == "mail_list_recent":
        if run.ok:
            summary = payload.get("summary")
            return str(summary) if summary else "No recent mail."
        return f"Couldn't list mail: {run.error or payload.get('error', 'failed')}"

    if tool == "mail_compose":
        if run.ok:
            return run.detail or payload.get("detail") or "Opened a draft in Mail."
        return f"Couldn't compose mail: {run.error or payload.get('error', 'failed')}"

    if tool == "messages_open_chat":
        buddy = task.arguments.get("buddy", "contact")
        if run.ok:
            return run.detail or payload.get("detail") or f"Opened Messages with {buddy}."
        return f"Couldn't open Messages: {run.error or payload.get('error', 'failed')}"

    if tool == "notes_append":
        if run.ok:
            return run.detail or payload.get("detail") or "Updated note in Notes."
        return f"Couldn't append to note: {run.error or payload.get('error', 'failed')}"

    if tool == "finder_open_path":
        if run.ok:
            return run.detail or payload.get("detail") or "Opened folder in Finder."
        return f"Couldn't open folder: {run.error or payload.get('error', 'failed')}"

    if tool == "finder_list":
        if run.ok:
            summary = payload.get("summary")
            return str(summary) if summary else "Folder is empty."
        return f"Couldn't list folder: {run.error or payload.get('error', 'failed')}"

    if tool == "list_installed_apps":
        if run.ok:
            summary = payload.get("summary")
            return f"Installed apps: {summary}" if summary else "No apps found."
        return f"Couldn't list apps: {run.error or payload.get('error', 'failed')}"

    if tool == "launch_installed_app":
        app = task.arguments.get("app_name", "app")
        if run.ok:
            return run.detail or payload.get("detail") or f"Launched {app}."
        return f"Couldn't launch {app}: {run.error or payload.get('error', 'failed')}"

    if tool == "reminders_list":
        if run.ok:
            summary = payload.get("summary")
            return str(summary) if summary else "No reminders found."
        return f"Couldn't list reminders: {run.error or payload.get('error', 'failed')}"

    if tool == "contacts_search":
        if run.ok:
            summary = payload.get("summary")
            return str(summary) if summary else "No contacts found."
        return f"Couldn't search contacts: {run.error or payload.get('error', 'failed')}"

    if tool in ("safari_search", "web_search", "browser_search"):
        if run.ok:
            summary = _parse(run.raw_json).get("summary")
            if summary:
                return str(summary)
            return run.detail or "Completed web search."
        return f"Couldn't search the web: {run.error or _parse(run.raw_json).get('error', 'failed')}"

    if tool == "browser_navigate":
        if run.ok:
            return _parse(run.raw_json).get("summary") or run.detail or "Opened page in browser."
        return f"Couldn't open URL: {run.error or _parse(run.raw_json).get('error', 'failed')}"

    if tool == "browser_read_page":
        if run.ok:
            summary = _parse(run.raw_json).get("summary")
            return str(summary) if summary else "Read page in browser."
        return f"Couldn't read page: {run.error or _parse(run.raw_json).get('error', 'failed')}"

    if tool == "gmail_open_web":
        if run.ok:
            return _parse(run.raw_json).get("summary") or run.detail or "Opened Gmail in the browser."
        return f"Couldn't open Gmail: {run.error or _parse(run.raw_json).get('error', 'failed')}"

    if tool == "safari_open_url":
        if run.ok:
            summary = _parse(run.raw_json).get("summary")
            return str(summary) if summary else run.detail or "Opened page in Safari."
        return f"Couldn't open URL in Safari: {run.error or _parse(run.raw_json).get('error', 'failed')}"

    if tool == "safari_read_page":
        if run.ok:
            summary = _parse(run.raw_json).get("summary")
            return str(summary) if summary else "Read Safari page."
        return f"Couldn't read Safari page: {run.error or _parse(run.raw_json).get('error', 'failed')}"

    if tool == "safari_click":
        if run.ok:
            summary = _parse(run.raw_json).get("summary")
            return str(summary) if summary else "Clicked in Safari."
        return f"Couldn't click in Safari: {run.error or _parse(run.raw_json).get('error', 'failed')}"

    if tool == "maps_open" or tool == "maps_directions":
        if run.ok:
            return payload.get("detail") or run.detail or "Opened Maps."
        return f"Couldn't open Maps: {run.error or payload.get('error', 'failed')}"

    if run.ok:
        return run.detail or "Done."
    return f"{tool} failed: {run.error or 'unknown error'}"


def aggregate_reply(tasks: List[PlannedTask], results: List[TaskRunResult]) -> str:
    by_id = {r.task_id: r for r in results}
    lines: List[str] = []
    for task in tasks:
        run = by_id.get(task.id)
        if not run:
            continue
        lines.append(line_for_result(task, run))
    return "\n".join(lines) if lines else "I couldn't run any of those actions."
