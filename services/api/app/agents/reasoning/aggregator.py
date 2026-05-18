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


def _failure_reason(run: TaskRunResult, payload: dict) -> str:
    reason = (run.error or payload.get("error") or payload.get("detail") or "").strip()
    return reason or "failed without details"


def _partial_reason(payload: dict) -> str:
    if isinstance(payload.get("errors"), list) and payload.get("errors"):
        return str(payload["errors"][0])
    if payload.get("error"):
        return str(payload.get("error"))
    if payload.get("failed_count"):
        return f"{payload.get('failed_count')} step(s) failed"
    if payload.get("detail"):
        return str(payload.get("detail"))
    return "some steps failed"


def _is_partial_success(run: TaskRunResult, payload: dict) -> bool:
    if not run.ok:
        return False
    if payload.get("partial") is True:
        return True
    failed_count = payload.get("failed_count")
    if isinstance(failed_count, int) and failed_count > 0:
        return True
    errors = payload.get("errors")
    if isinstance(errors, list) and len(errors) > 0:
        return True
    return False


def line_for_result(task: PlannedTask, run: TaskRunResult) -> str:
    payload = _parse(run.raw_json)
    tool = run.tool

    if tool == "launch_app":
        app = task.arguments.get("app_id", "the app")
        if _is_partial_success(run, payload):
            return f"Partially opened {app}: {_partial_reason(payload)}."
        if run.ok:
            return f"Opened {app}."
        err = _failure_reason(run, payload)
        return f"Couldn't open {app}: {err}"

    if tool == "reminders_add":
        title = task.arguments.get("title", "reminder")
        if _is_partial_success(run, payload):
            return f"Partially added reminder {title!r}: {_partial_reason(payload)}."
        if run.ok:
            detail = run.detail or payload.get("detail") or ""
            return detail if detail else f"Added reminder {title!r}."
        return f"Couldn't add reminder {title!r}: {_failure_reason(run, payload)}"

    if tool == "notes_create":
        title = task.arguments.get("title", "note")
        if _is_partial_success(run, payload):
            return f"Partially created note {title!r}: {_partial_reason(payload)}."
        if run.ok:
            detail = run.detail or payload.get("detail") or ""
            return detail if detail else f"Added note {title!r} in Notes."
        return f"Couldn't create note: {_failure_reason(run, payload)}"

    if tool == "calendar_list_events":
        if _is_partial_success(run, payload):
            return f"Partially read Calendar: {_partial_reason(payload)}."
        if run.ok:
            summary = payload.get("summary")
            if summary:
                return str(summary)
            return "No calendar events in that range."
        return f"Couldn't read Calendar: {_failure_reason(run, payload)}"

    if tool == "calendar_create_event":
        title = task.arguments.get("title", "event")
        if _is_partial_success(run, payload):
            return f"Partially created calendar event {title!r}: {_partial_reason(payload)}."
        if run.ok:
            return run.detail or payload.get("detail") or f"Created event {title!r}."
        return f"Couldn't create calendar event: {_failure_reason(run, payload)}"

    if tool == "mail_unread_count":
        if _is_partial_success(run, payload):
            return f"Partially read Mail: {_partial_reason(payload)}."
        if run.ok:
            return str(payload.get("summary") or run.detail or "Checked Mail.")
        return f"Couldn't read Mail: {_failure_reason(run, payload)}"

    if tool == "mail_list_recent":
        if _is_partial_success(run, payload):
            return f"Partially listed mail: {_partial_reason(payload)}."
        if run.ok:
            summary = payload.get("summary")
            return str(summary) if summary else "No recent mail."
        return f"Couldn't list mail: {_failure_reason(run, payload)}"

    if tool == "mail_compose":
        if _is_partial_success(run, payload):
            return f"Partially composed mail: {_partial_reason(payload)}."
        if run.ok:
            return run.detail or payload.get("detail") or "Opened a draft in Mail."
        return f"Couldn't compose mail: {_failure_reason(run, payload)}"

    if tool == "messages_open_chat":
        buddy = task.arguments.get("buddy", "contact")
        if _is_partial_success(run, payload):
            return f"Partially opened Messages with {buddy}: {_partial_reason(payload)}."
        if run.ok:
            return run.detail or payload.get("detail") or f"Opened Messages with {buddy}."
        return f"Couldn't open Messages: {_failure_reason(run, payload)}"

    if tool == "notes_append":
        if _is_partial_success(run, payload):
            return f"Partially updated note: {_partial_reason(payload)}."
        if run.ok:
            return run.detail or payload.get("detail") or "Updated note in Notes."
        return f"Couldn't append to note: {_failure_reason(run, payload)}"

    if tool == "finder_open_path":
        if _is_partial_success(run, payload):
            return f"Partially opened folder in Finder: {_partial_reason(payload)}."
        if run.ok:
            return run.detail or payload.get("detail") or "Opened folder in Finder."
        return f"Couldn't open folder: {_failure_reason(run, payload)}"

    if tool == "finder_list":
        if _is_partial_success(run, payload):
            return f"Partially listed folder: {_partial_reason(payload)}."
        if run.ok:
            summary = payload.get("summary")
            return str(summary) if summary else "Folder is empty."
        return f"Couldn't list folder: {_failure_reason(run, payload)}"

    if tool == "list_installed_apps":
        if _is_partial_success(run, payload):
            return f"Partially listed apps: {_partial_reason(payload)}."
        if run.ok:
            summary = payload.get("summary")
            return f"Installed apps: {summary}" if summary else "No apps found."
        return f"Couldn't list apps: {_failure_reason(run, payload)}"

    if tool == "launch_installed_app":
        app = task.arguments.get("app_name", "app")
        if _is_partial_success(run, payload):
            return f"Partially launched {app}: {_partial_reason(payload)}."
        if run.ok:
            return run.detail or payload.get("detail") or f"Launched {app}."
        return f"Couldn't launch {app}: {_failure_reason(run, payload)}"

    if tool == "reminders_list":
        if _is_partial_success(run, payload):
            return f"Partially listed reminders: {_partial_reason(payload)}."
        if run.ok:
            summary = payload.get("summary")
            return str(summary) if summary else "No reminders found."
        return f"Couldn't list reminders: {_failure_reason(run, payload)}"

    if tool == "contacts_search":
        if _is_partial_success(run, payload):
            return f"Partially searched contacts: {_partial_reason(payload)}."
        if run.ok:
            summary = payload.get("summary")
            return str(summary) if summary else "No contacts found."
        return f"Couldn't search contacts: {_failure_reason(run, payload)}"

    if tool in ("safari_search", "web_search", "browser_search"):
        if _is_partial_success(run, payload):
            return f"Partially completed search: {_partial_reason(payload)}."
        if run.ok:
            summary = payload.get("summary")
            if summary:
                return str(summary)
            return run.detail or "Completed web search."
        return f"Couldn't search the web: {_failure_reason(run, payload)}"

    if tool == "browser_navigate":
        if _is_partial_success(run, payload):
            return f"Partially opened URL: {_partial_reason(payload)}."
        if run.ok:
            return payload.get("summary") or run.detail or "Opened page in browser."
        return f"Couldn't open URL: {_failure_reason(run, payload)}"

    if tool == "browser_read_page":
        if _is_partial_success(run, payload):
            return f"Partially read page: {_partial_reason(payload)}."
        if run.ok:
            summary = payload.get("summary")
            return str(summary) if summary else "Read page in browser."
        return f"Couldn't read page: {_failure_reason(run, payload)}"

    if tool == "gmail_open_web":
        if _is_partial_success(run, payload):
            return f"Partially opened Gmail: {_partial_reason(payload)}."
        if run.ok:
            return payload.get("summary") or run.detail or "Opened Gmail in the browser."
        return f"Couldn't open Gmail: {_failure_reason(run, payload)}"

    if tool == "safari_open_url":
        if _is_partial_success(run, payload):
            return f"Partially opened URL in Safari: {_partial_reason(payload)}."
        if run.ok:
            summary = payload.get("summary")
            return str(summary) if summary else run.detail or "Opened page in Safari."
        return f"Couldn't open URL in Safari: {_failure_reason(run, payload)}"

    if tool == "safari_read_page":
        if _is_partial_success(run, payload):
            return f"Partially read Safari page: {_partial_reason(payload)}."
        if run.ok:
            summary = payload.get("summary")
            return str(summary) if summary else "Read Safari page."
        return f"Couldn't read Safari page: {_failure_reason(run, payload)}"

    if tool == "safari_click":
        if _is_partial_success(run, payload):
            return f"Partially clicked in Safari: {_partial_reason(payload)}."
        if run.ok:
            summary = payload.get("summary")
            return str(summary) if summary else "Clicked in Safari."
        return f"Couldn't click in Safari: {_failure_reason(run, payload)}"

    if tool == "maps_open" or tool == "maps_directions":
        if _is_partial_success(run, payload):
            return f"Partially opened Maps: {_partial_reason(payload)}."
        if run.ok:
            return payload.get("detail") or run.detail or "Opened Maps."
        return f"Couldn't open Maps: {_failure_reason(run, payload)}"

    if run.ok:
        return run.detail or "Done."
    return f"{tool} failed: {_failure_reason(run, payload)}"


def aggregate_reply(tasks: List[PlannedTask], results: List[TaskRunResult]) -> str:
    by_id = {r.task_id: r for r in results}
    lines: List[str] = []
    ok_count = 0
    fail_count = 0
    skipped_count = 0
    for task in tasks:
        run = by_id.get(task.id)
        if not run:
            skipped_count += 1
            lines.append(f"Skipped {task.tool}: no result returned.")
            continue
        if run.ok:
            ok_count += 1
        else:
            fail_count += 1
        lines.append(line_for_result(task, run))
    if not lines:
        return "I couldn't run any of those actions."
    if fail_count == 0 and skipped_count == 0:
        return "\n".join(lines)
    header = f"Completed {ok_count} step(s)"
    if fail_count:
        header += f"; {fail_count} failed"
    if skipped_count:
        header += f"; {skipped_count} skipped"
    header += "."
    return "\n".join([header, *lines])
