"""Human-readable status lines while TaskGraph tasks run (overlay captions)."""

from __future__ import annotations

from app.agents.reasoning.task_graph import PlannedTask


def status_for_task(task: PlannedTask) -> str:
    tool = task.tool
    args = task.arguments

    if tool == "launch_app":
        app = args.get("app_id", "app")
        return f"Opening {app}…"
    if tool in ("safari_search", "web_search", "browser_search"):
        q = args.get("query", "")
        return f"Searching the web for {q!r}…" if q else "Searching the web…"
    if tool == "browser_navigate":
        return "Opening page in browser…"
    if tool == "browser_read_page":
        return "Reading page…"
    if tool == "gmail_open_web":
        return "Opening Gmail…"
    if tool == "safari_open_url":
        return "Opening link…"
    if tool == "safari_read_page":
        return "Reading page…"
    if tool == "safari_click":
        return "Following link…"
    if tool == "reminders_add":
        title = args.get("title", "reminder")
        return f"Adding reminder {title!r}…"
    if tool == "notes_create":
        title = args.get("title") or args.get("body", "note")
        short = (str(title)[:60] + "…") if len(str(title)) > 60 else str(title)
        return f"Writing note {short!r}…"
    if tool == "calendar_list_events":
        return "Reading Calendar…"
    if tool == "calendar_create_event":
        title = args.get("title", "event")
        return f"Scheduling {title!r}…"
    if tool == "mail_unread_count":
        return "Checking unread mail…"
    if tool == "mail_list_recent":
        return "Reading recent mail…"
    if tool == "mail_compose":
        return "Opening mail draft…"
    if tool == "messages_open_chat":
        who = args.get("buddy", "contact")
        return f"Opening Messages with {who}…"
    if tool == "notes_append":
        return "Updating note…"
    if tool == "finder_open_path":
        return "Opening folder in Finder…"
    if tool == "finder_list":
        return "Listing folder…"
    if tool == "list_installed_apps":
        return "Scanning installed apps…"
    if tool == "launch_installed_app":
        app = args.get("app_name", "app")
        return f"Launching {app}…"
    if tool == "reminders_list":
        return "Listing reminders…"
    if tool == "contacts_search":
        return "Searching contacts…"
    if tool in ("maps_open", "maps_directions"):
        return "Opening Maps…"
    return f"Running {tool}…"
