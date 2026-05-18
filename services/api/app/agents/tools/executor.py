"""
Execute agent tools against local services (allow-lists enforced here).
"""

from __future__ import annotations

import json
import logging
import sys
from typing import Any

from app.agents.tools.registry import TOOL_NAMES
from app.core.config import get_settings
from app.observation import frontmost as frontmost_obs
from app.services import automation as automation_service
from app.services.macos import calendar as calendar_svc
from app.services.macos import contacts as contacts_svc
from app.services.macos import maps as maps_svc
from app.services.macos import finder as finder_svc
from app.services.macos import installed_apps as installed_apps_svc
from app.services.macos import mail as mail_svc
from app.services.macos import messages as messages_svc
from app.services.macos.finder_paths import FinderPathError
from app.services.macos import notes as notes_svc
from app.services.macos import reminders as reminders_svc
from app.services.macos import safari as safari_svc
from app.agents.tools import playwright_browser
from app.services import web_search as web_search_svc
from app.services.macos.scripting import MacScriptError

logger = logging.getLogger(__name__)


class ToolExecutionError(Exception):
    """Tool call failed in a user-visible way."""


def execute_tool(name: str, arguments: dict[str, Any] | str | None) -> str:
    if name not in TOOL_NAMES:
        raise ToolExecutionError(f"Unknown tool: {name}")

    args: dict[str, Any]
    if arguments is None:
        args = {}
    elif isinstance(arguments, str):
        try:
            args = json.loads(arguments) if arguments.strip() else {}
        except json.JSONDecodeError as exc:
            raise ToolExecutionError(f"Invalid tool arguments JSON: {exc}") from exc
    else:
        args = arguments

    if name == "launch_app":
        return _launch_app(args)
    if name == "get_frontmost_app":
        return _get_frontmost_app()
    if name == "list_allowed_apps":
        return _list_allowed_apps()
    if name == "calendar_list_events":
        return _calendar_list_events(args)
    if name == "maps_open":
        return _maps_open(args)
    if name == "maps_directions":
        return _maps_directions(args)
    if name == "contacts_search":
        return _contacts_search(args)
    if name == "safari_search":
        return _safari_search(args)
    if name == "safari_open_url":
        return _safari_open_url(args)
    if name == "safari_read_page":
        return _safari_read_page(args)
    if name == "safari_click":
        return _safari_click(args)
    if name == "reminders_list":
        return _reminders_list(args)
    if name == "reminders_add":
        return _reminders_add(args)
    if name == "notes_create":
        return _notes_create(args)
    if name == "notes_append":
        return _notes_append(args)
    if name == "calendar_create_event":
        return _calendar_create_event(args)
    if name == "mail_unread_count":
        return _mail_unread_count()
    if name == "mail_list_recent":
        return _mail_list_recent(args)
    if name == "mail_compose":
        return _mail_compose(args)
    if name == "messages_open_chat":
        return _messages_open_chat(args)
    if name == "finder_open_path":
        return _finder_open_path(args)
    if name == "finder_list":
        return _finder_list(args)
    if name == "list_installed_apps":
        return _list_installed_apps(args)
    if name == "launch_installed_app":
        return _launch_installed_app(args)
    if name == "web_search":
        return _web_search(args)
    if name == "browser_navigate":
        return _browser_navigate(args)
    if name == "browser_search":
        return _browser_search(args)
    if name == "browser_read_page":
        return _browser_read_page(args)
    if name == "gmail_open_web":
        return _gmail_open_web()
    raise ToolExecutionError(f"Unhandled tool: {name}")


def _macos_only_error(tool: str) -> str:
    return json.dumps({"ok": False, "error": f"{tool} requires macOS"})


def _permission_hint(exc: MacScriptError) -> str:
    return (
        f"{exc}. Grant Automation access in System Settings → Privacy & Security "
        "(Calendar, Contacts, Reminders, or Notes as needed)."
    )


def _launch_app(args: dict[str, Any]) -> str:
    app_id = (args.get("app_id") or "").strip()
    if not app_id:
        raise ToolExecutionError("launch_app requires app_id")
    try:
        msg = automation_service.launch_desktop_app(app_id)
        logger.info("launch_app_ok app_id=%s detail=%s", app_id, msg)
        return json.dumps({"ok": True, "app_id": app_id, "detail": msg})
    except automation_service.AutomationError as exc:
        logger.info("launch_app_denied app_id=%s err=%s", app_id, exc)
        return json.dumps({"ok": False, "app_id": app_id, "error": str(exc)})


def _get_frontmost_app() -> str:
    name = frontmost_obs.fetch_frontmost_app_name()
    if not name:
        return json.dumps({"ok": False, "error": "frontmost_app_unavailable"})
    return json.dumps({"ok": True, "app": name})


def _list_allowed_apps() -> str:
    apps = sorted(get_settings().allowed_app_ids)
    return json.dumps({"ok": True, "apps": apps, "count": len(apps)})


def _calendar_list_events(args: dict[str, Any]) -> str:
    if sys.platform != "darwin":
        return _macos_only_error("calendar_list_events")
    try:
        events = calendar_svc.list_events(
            range_hint=args.get("range_hint"),
            start_iso=args.get("start_iso"),
            end_iso=args.get("end_iso"),
            limit=int(args.get("limit") or 25),
        )
        return json.dumps(
            {
                "ok": True,
                "count": len(events),
                "events": [e.to_dict() for e in events],
                "summary": calendar_svc.format_events_reply(events),
            }
        )
    except MacScriptError as exc:
        return json.dumps({"ok": False, "error": _permission_hint(exc)})


def _maps_open(args: dict[str, Any]) -> str:
    if sys.platform != "darwin":
        return _macos_only_error("maps_open")
    try:
        detail = maps_svc.open_maps(query=args.get("query"), address=args.get("address"))
        return json.dumps({"ok": True, "detail": detail})
    except (MacScriptError, OSError) as exc:
        return json.dumps({"ok": False, "error": str(exc)})


def _maps_directions(args: dict[str, Any]) -> str:
    if sys.platform != "darwin":
        return _macos_only_error("maps_directions")
    dest = (args.get("destination") or "").strip()
    if not dest:
        raise ToolExecutionError("maps_directions requires destination")
    try:
        detail = maps_svc.open_directions(
            destination=dest,
            origin=args.get("origin"),
            mode=str(args.get("mode") or "d"),
        )
        return json.dumps({"ok": True, "detail": detail})
    except (MacScriptError, OSError) as exc:
        return json.dumps({"ok": False, "error": str(exc)})


def _contacts_search(args: dict[str, Any]) -> str:
    if sys.platform != "darwin":
        return _macos_only_error("contacts_search")
    query = (args.get("query") or "").strip()
    if not query:
        raise ToolExecutionError("contacts_search requires query")
    try:
        matches = contacts_svc.search_contacts(query, limit=int(args.get("limit") or 10))
        return json.dumps(
            {
                "ok": True,
                "count": len(matches),
                "contacts": [m.to_dict() for m in matches],
                "summary": contacts_svc.format_contacts_reply(matches, query=query),
            }
        )
    except MacScriptError as exc:
        return json.dumps({"ok": False, "error": _permission_hint(exc)})


def _safari_search(args: dict[str, Any]) -> str:
    if sys.platform != "darwin":
        return _macos_only_error("safari_search")
    query = (args.get("query") or "").strip()
    if not query:
        raise ToolExecutionError("safari_search requires query")
    read_results = args.get("read_results", True)
    try:
        if read_results:
            payload = safari_svc.search_and_summarize(query, limit=int(args.get("limit") or 6))
        else:
            detail = safari_svc.open_search(query)
            payload = {"ok": True, "detail": detail, "summary": detail, "results": [], "count": 0}
        return json.dumps(payload)
    except (MacScriptError, OSError) as exc:
        return json.dumps({"ok": False, "error": str(exc)})


def _safari_open_url(args: dict[str, Any]) -> str:
    if sys.platform != "darwin":
        return _macos_only_error("safari_open_url")
    url = (args.get("url") or "").strip()
    if not url:
        raise ToolExecutionError("safari_open_url requires url")
    read_page = bool(args.get("read_page", True))
    try:
        if read_page:
            payload = safari_svc.open_url_and_read(url, max_chars=int(args.get("max_chars") or 4000))
        else:
            detail = safari_svc.open_url(url)
            payload = {"ok": True, "detail": detail, "summary": detail, "url": url}
        return json.dumps(payload)
    except (MacScriptError, OSError) as exc:
        return json.dumps({"ok": False, "error": str(exc)})


def _safari_read_page(args: dict[str, Any]) -> str:
    if sys.platform != "darwin":
        return _macos_only_error("safari_read_page")
    try:
        text = safari_svc.read_front_tab_page_text(
            max_chars=int(args.get("max_chars") or 4000),
            wait_sec=float(args.get("wait_sec") or 0.5),
        )
        summary = safari_svc.format_page_reply("", text, opened=False)
        return json.dumps({"ok": True, "text": text, "summary": summary, "chars": len(text)})
    except MacScriptError as exc:
        return json.dumps({"ok": False, "error": str(exc)})


def _safari_click(args: dict[str, Any]) -> str:
    if sys.platform != "darwin":
        return _macos_only_error("safari_click")
    try:
        idx = args.get("result_index")
        payload = safari_svc.click_front_tab_link(
            result_index=int(idx) if idx is not None else None,
            link_text=args.get("link_text"),
            button_text=args.get("button_text"),
        )
        return json.dumps(payload)
    except (MacScriptError, ValueError, TypeError) as exc:
        return json.dumps({"ok": False, "error": str(exc), "summary": str(exc)})


def _reminders_list(args: dict[str, Any]) -> str:
    if sys.platform != "darwin":
        return _macos_only_error("reminders_list")
    try:
        items = reminders_svc.list_reminders(
            list_name=args.get("list_name"),
            limit=int(args.get("limit") or 20),
            include_completed=bool(args.get("include_completed")),
        )
        return json.dumps(
            {
                "ok": True,
                "count": len(items),
                "reminders": [i.to_dict() for i in items],
                "summary": reminders_svc.format_reminders_reply(items),
            }
        )
    except MacScriptError as exc:
        return json.dumps({"ok": False, "error": _permission_hint(exc)})


def _notes_append(args: dict[str, Any]) -> str:
    if sys.platform != "darwin":
        return _macos_only_error("notes_append")
    title = (args.get("title") or "").strip()
    body = (args.get("body") or "").strip()
    if not body:
        raise ToolExecutionError("notes_append requires body")
    try:
        name = notes_svc.append_to_note(title=title, body=body)
        return json.dumps({"ok": True, "detail": f"Appended to note {name!r}.", "title": name})
    except MacScriptError as exc:
        return json.dumps({"ok": False, "error": _permission_hint(exc)})


def _calendar_create_event(args: dict[str, Any]) -> str:
    if sys.platform != "darwin":
        return _macos_only_error("calendar_create_event")
    title = (args.get("title") or "").strip()
    if not title:
        raise ToolExecutionError("calendar_create_event requires title")
    try:
        created = calendar_svc.create_event(
            title=title,
            start_iso=args.get("start_iso"),
            end_iso=args.get("end_iso"),
            calendar_name=args.get("calendar_name"),
            location=(args.get("location") or ""),
            duration_minutes=int(args.get("duration_minutes") or 60),
        )
        return json.dumps(
            {
                "ok": True,
                "title": created,
                "detail": f"Created calendar event {created!r}. Check Calendar to confirm.",
            }
        )
    except MacScriptError as exc:
        return json.dumps({"ok": False, "error": _permission_hint(exc)})


def _mail_unread_count() -> str:
    if sys.platform != "darwin":
        return _macos_only_error("mail_unread_count")
    try:
        count = mail_svc.unread_count()
        summary = f"You have {count} unread message{'s' if count != 1 else ''} in Mail."
        return json.dumps({"ok": True, "count": count, "summary": summary})
    except MacScriptError as exc:
        return json.dumps({"ok": False, "error": _permission_hint(exc)})


def _mail_list_recent(args: dict[str, Any]) -> str:
    if sys.platform != "darwin":
        return _macos_only_error("mail_list_recent")
    try:
        items = mail_svc.list_recent(limit=int(args.get("limit") or 10))
        return json.dumps(
            {
                "ok": True,
                "count": len(items),
                "messages": [m.to_dict() for m in items],
                "summary": mail_svc.format_recent_reply(items),
            }
        )
    except MacScriptError as exc:
        return json.dumps({"ok": False, "error": _permission_hint(exc)})


def _mail_compose(args: dict[str, Any]) -> str:
    if sys.platform != "darwin":
        return _macos_only_error("mail_compose")
    try:
        detail = mail_svc.compose_draft(
            to=args.get("to"),
            subject=(args.get("subject") or ""),
            body=(args.get("body") or ""),
        )
        return json.dumps({"ok": True, "detail": detail})
    except MacScriptError as exc:
        return json.dumps({"ok": False, "error": _permission_hint(exc)})


def _finder_open_path(args: dict[str, Any]) -> str:
    if sys.platform != "darwin":
        return _macos_only_error("finder_open_path")
    path = (args.get("path") or "").strip()
    if not path:
        raise ToolExecutionError("finder_open_path requires path")
    try:
        opened = finder_svc.open_in_finder(path)
        return json.dumps({"ok": True, "path": opened, "detail": f"Opened {opened} in Finder."})
    except (FinderPathError, MacScriptError) as exc:
        return json.dumps({"ok": False, "error": str(exc)})


def _finder_list(args: dict[str, Any]) -> str:
    if sys.platform != "darwin":
        return _macos_only_error("finder_list")
    path = (args.get("path") or "Documents").strip()
    try:
        entries = finder_svc.list_folder(path=path, limit=int(args.get("limit") or 40))
        label = path or "folder"
        return json.dumps(
            {
                "ok": True,
                "count": len(entries),
                "entries": [e.to_dict() for e in entries],
                "summary": finder_svc.format_listing_reply(entries, folder_label=label),
            }
        )
    except (FinderPathError, MacScriptError) as exc:
        return json.dumps({"ok": False, "error": str(exc)})


def _list_installed_apps(args: dict[str, Any]) -> str:
    if sys.platform != "darwin":
        return _macos_only_error("list_installed_apps")
    limit = int(args.get("limit") or 80)
    apps = list(installed_apps_svc.list_installed_apps(limit=limit))
    summary = ", ".join(apps[:25])
    if len(apps) > 25:
        summary += f", … ({len(apps)} total)"
    return json.dumps({"ok": True, "count": len(apps), "apps": list(apps), "summary": summary or "No apps found."})


def _launch_installed_app(args: dict[str, Any]) -> str:
    if sys.platform != "darwin":
        return _macos_only_error("launch_installed_app")
    app_name = (args.get("app_name") or args.get("app_id") or "").strip()
    if not app_name:
        raise ToolExecutionError("launch_installed_app requires app_name")
    try:
        bundle = installed_apps_svc.launch_installed_app(app_name)
        return json.dumps({"ok": True, "app_name": app_name, "detail": f"Launched {app_name}.", "bundle": bundle})
    except (ValueError, RuntimeError) as exc:
        return json.dumps({"ok": False, "app_name": app_name, "error": str(exc)})


def _messages_open_chat(args: dict[str, Any]) -> str:
    if sys.platform != "darwin":
        return _macos_only_error("messages_open_chat")
    buddy = (args.get("buddy") or "").strip()
    if not buddy:
        raise ToolExecutionError("messages_open_chat requires buddy")
    try:
        detail = messages_svc.open_chat(buddy=buddy)
        return json.dumps({"ok": True, "detail": detail})
    except MacScriptError as exc:
        return json.dumps({"ok": False, "error": _permission_hint(exc)})


def _notes_create(args: dict[str, Any]) -> str:
    if sys.platform != "darwin":
        return _macos_only_error("notes_create")
    title = (args.get("title") or "").strip()
    body = (args.get("body") or title).strip()
    if not title and not body:
        raise ToolExecutionError("notes_create requires title or body")
    try:
        name = notes_svc.create_note(title=title or body[:80], body=body or title)
        return json.dumps({"ok": True, "detail": f"Added note {name!r} in Notes.", "title": name})
    except MacScriptError as exc:
        return json.dumps({"ok": False, "error": _permission_hint(exc)})


def _reminders_add(args: dict[str, Any]) -> str:
    if sys.platform != "darwin":
        return _macos_only_error("reminders_add")
    title = (args.get("title") or "").strip()
    if not title:
        raise ToolExecutionError("reminders_add requires title")
    try:
        detail = reminders_svc.add_reminder(
            title,
            list_name=args.get("list_name"),
            body=args.get("body"),
            due_iso=args.get("due_iso"),
        )
        return json.dumps({"ok": True, "detail": detail})
    except MacScriptError as exc:
        return json.dumps({"ok": False, "error": _permission_hint(exc)})


def _web_search(args: dict[str, Any]) -> str:
    query = (args.get("query") or "").strip()
    if not query:
        raise ToolExecutionError("web_search requires query")
    read_results = bool(args.get("read_results", True))
    limit = int(args.get("limit") or 6)
    return web_search_svc.run_web_search_json(query, read_results=read_results, limit=limit)


def _browser_search(args: dict[str, Any]) -> str:
    query = (args.get("query") or "").strip()
    if not query:
        raise ToolExecutionError("browser_search requires query")
    engine = (get_settings().omniboard_safari_search_engine or "google").strip().lower()
    return playwright_browser.browser_search_json(
        query,
        limit=int(args.get("limit") or 6),
        wait_ms=int(args.get("wait_ms") or 2000),
        engine=engine,
    )


def _browser_read_page(args: dict[str, Any]) -> str:
    url = (args.get("url") or "").strip()
    if not url:
        raise ToolExecutionError("browser_read_page requires url")
    return playwright_browser.browser_read_page_json(
        url,
        max_chars=int(args.get("max_chars") or 6000),
        wait_ms=int(args.get("wait_ms") or 2000),
    )


def _gmail_open_web() -> str:
    detail = (
        "Opened Gmail in the browser. Sign in there if needed — "
        "for local inbox use Mail.app (Tier B: mail_list_recent / mail_unread_count)."
    )
    payload = playwright_browser.browser_navigate("https://mail.google.com", wait_ms=2500)
    if payload.get("ok"):
        payload["detail"] = detail
        payload["summary"] = detail
    return json.dumps(payload)


def _browser_navigate(args: dict[str, Any]) -> str:
    url = (args.get("url") or "").strip()
    if not url:
        raise ToolExecutionError("browser_navigate requires url")
    wait_ms = int(args.get("wait_ms") or 1500)
    try:
        return playwright_browser.browser_navigate_json(url, wait_ms=wait_ms)
    except ValueError as exc:
        return json.dumps({"ok": False, "error": str(exc)})
