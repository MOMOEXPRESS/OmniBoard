"""
Sandboxed automation helpers for desktop workflows (macOS + Linux).

WHY strict: user-supplied strings must never become shell glue. We spawn argv
lists, enforce timeouts, and only allow commands/apps explicitly configured.
"""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
import urllib.parse
from pathlib import Path
from typing import List, Sequence

from app.core.config import get_settings


class AutomationError(Exception):
    """Raised when a requested action violates sandbox rules."""


def _which(name: str) -> str | None:
    return shutil.which(name)


def run_whitelisted_command(argv: Sequence[str], timeout_sec: float = 8.0) -> str:
    """
    Execute `argv[0]` if it is on the configured whitelist; never uses `shell=True`.

    WHY whitelist on basename: users configure `echo,python3,xdg-open` etc. Full
    paths are rejected to avoid `/bin/bash` style escapes.
    """
    if not argv:
        raise AutomationError("Empty argv")
    exe = Path(argv[0]).name
    settings = get_settings()
    allowed = set(settings.allowed_command_names)
    if exe not in allowed:
        raise AutomationError(f"Command not allowed: {exe}")
    resolved = _which(exe)
    if not resolved:
        raise AutomationError(f"Executable not found on PATH: {exe}")
    if Path(resolved).name != exe:
        raise AutomationError("Resolved executable name mismatch")
    proc = subprocess.run(
        [resolved, *list(argv)[1:]],
        capture_output=True,
        text=True,
        timeout=timeout_sec,
        shell=False,
        env={**os.environ},
    )
    if proc.returncode != 0:
        raise AutomationError(proc.stderr.strip() or f"exit {proc.returncode}")
    return (proc.stdout or "").strip()


def open_url(url: str, timeout_sec: float = 8.0) -> str:
    """Open a URL in the default browser (`open` on macOS, `xdg-open` on Linux)."""
    parsed = urllib.parse.urlparse(url)
    if parsed.scheme not in {"http", "https"}:
        raise AutomationError("Only http(s) URLs are allowed")
    if sys.platform == "darwin":
        open_bin = _which("open")
        if not open_bin:
            raise AutomationError("`open` not found — unexpected on macOS")
        proc = subprocess.run(
            [open_bin, url],
            capture_output=True,
            text=True,
            timeout=timeout_sec,
            shell=False,
        )
        if proc.returncode != 0:
            raise AutomationError(proc.stderr.strip() or f"exit {proc.returncode}")
        return "opened-open"
    xdg = _which("xdg-open")
    if not xdg:
        raise AutomationError("xdg-open not found — install xdg-utils (usually preinstalled)")
    proc = subprocess.run(
        [xdg, url],
        capture_output=True,
        text=True,
        timeout=timeout_sec,
        shell=False,
    )
    if proc.returncode != 0:
        raise AutomationError(proc.stderr.strip() or f"exit {proc.returncode}")
    return "opened"


def _normalize_desktop_id(app_id: str) -> str:
    """Strip accidental directories — callers must pass a flat id."""
    return Path(app_id).name


_MACOS_APP_NAME_RE = re.compile(r"^[\w .\-']{1,128}$", re.UNICODE)


def _normalize_macos_app_name(app_id: str) -> str:
    """
    Validate an application name for `open -a`.

    Rejects paths, flag-like tokens, and shell metacharacters — value is passed
    as a single argv element to `/usr/bin/open`.
    """
    name = app_id.strip()
    if not name:
        raise AutomationError("app_id must not be empty")
    if "/" in name or "\\" in name or ".." in name:
        raise AutomationError("app_id must be an app name, not a path")
    if name.startswith("-"):
        raise AutomationError("app_id must not look like a CLI flag")
    if not _MACOS_APP_NAME_RE.fullmatch(name):
        raise AutomationError(
            "app_id contains unsupported characters — use a short app name like Safari or Calculator"
        )
    return name


def _launch_macos_app_with_open(app_name: str, timeout_sec: float) -> str:
    open_bin = _which("open")
    if not open_bin:
        raise AutomationError("`open` not found — unexpected on macOS")
    proc = subprocess.run(
        [open_bin, "-a", app_name],
        capture_output=True,
        text=True,
        timeout=timeout_sec,
        shell=False,
        env={**os.environ},
    )
    if proc.returncode != 0:
        err = (proc.stderr or proc.stdout or "").strip() or f"exit {proc.returncode}"
        raise AutomationError(f"`open -a` failed: {err}")
    return "launched-open-a"


def launch_desktop_app(app_id: str, timeout_sec: float = 8.0) -> str:
    """
    Launch a GUI app from the configured allow-list.

    - **macOS:** `open -a "<AppName>"` (e.g. `Safari`, `Calculator`). Set
      `OMNIBOARD_AUTOMATION_ALLOWED_APPS` to comma-separated names as for `open -a`.
    - **Linux:** `gtk-launch` / `gio launch` with a `.desktop` basename (e.g. `firefox.desktop`).
    """
    settings = get_settings()
    allowed_apps = settings.allowed_app_ids
    if not allowed_apps:
        raise AutomationError(
            "App launch disabled until you configure OMNIBOARD_AUTOMATION_ALLOWED_APPS "
            "(comma-separated app names on macOS, or .desktop basenames on Linux)."
        )

    if sys.platform == "darwin":
        normalized = _normalize_macos_app_name(app_id)
        resolved: str | None = None
        if normalized in allowed_apps:
            resolved = normalized
        elif app_id.strip() in allowed_apps:
            resolved = normalized
        else:
            for entry in allowed_apps:
                if entry.strip().lower() == normalized.lower():
                    resolved = entry.strip()
                    break
        if resolved is None:
            raise AutomationError(
                "App not allow-listed — add it to OMNIBOARD_AUTOMATION_ALLOWED_APPS in `.env`."
            )
        return _launch_macos_app_with_open(resolved, timeout_sec)

    if "/" in app_id or ".." in app_id:
        raise AutomationError("app_id must be a flat desktop id, not a path")
    normalized = _normalize_desktop_id(app_id)
    if normalized not in allowed_apps and app_id not in allowed_apps:
        raise AutomationError(
            "App not allow-listed — add it to OMNIBOARD_AUTOMATION_ALLOWED_APPS in `.env`."
        )

    gtk = _which("gtk-launch")
    if gtk:
        proc = subprocess.run(
            [gtk, normalized],
            capture_output=True,
            text=True,
            timeout=timeout_sec,
            shell=False,
        )
        if proc.returncode == 0:
            return "launched-gtk-launch"
    gio = _which("gio")
    if gio:
        proc = subprocess.run(
            [gio, "launch", normalized],
            capture_output=True,
            text=True,
            timeout=timeout_sec,
            shell=False,
        )
        if proc.returncode == 0:
            return "launched-gio"
    raise AutomationError(
        "Could not launch app — try `gtk-launch <desktop-id>` manually; see README."
    )


def parse_allowed_actions_json(raw: str | None) -> List[str]:
    """Placeholder helper for future structured `allowed_actions` in settings JSON."""
    if not raw:
        return []
    import json

    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        return []
    if isinstance(data, list):
        return [str(x) for x in data]
    return []
