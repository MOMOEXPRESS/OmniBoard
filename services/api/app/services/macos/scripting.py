"""
Run AppleScript via `osascript` with timeouts (same pattern as observation/frontmost).
"""

from __future__ import annotations

import logging
import subprocess
import sys
from typing import Optional

logger = logging.getLogger(__name__)


class MacScriptError(Exception):
    """AppleScript failed or platform unsupported."""


def require_macos() -> None:
    if sys.platform != "darwin":
        raise MacScriptError("This feature is only available on macOS.")


def run_applescript(source: str, *, timeout_sec: float = 15.0) -> str:
    require_macos()
    try:
        proc = subprocess.run(
            ["osascript", "-e", source],
            capture_output=True,
            text=True,
            timeout=timeout_sec,
            check=False,
        )
    except subprocess.TimeoutExpired as exc:
        raise MacScriptError(f"AppleScript timed out after {timeout_sec}s") from exc
    if proc.returncode != 0:
        err = (proc.stderr or proc.stdout or "").strip() or f"exit {proc.returncode}"
        raise MacScriptError(err)
    return (proc.stdout or "").strip()


def run_applescript_file(path: str, *args: str, timeout_sec: float = 15.0) -> str:
    require_macos()
    cmd = ["osascript", path, *[str(a) for a in args]]
    try:
        proc = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=timeout_sec,
            check=False,
        )
    except subprocess.TimeoutExpired as exc:
        raise MacScriptError(f"AppleScript timed out after {timeout_sec}s") from exc
    if proc.returncode != 0:
        err = (proc.stderr or proc.stdout or "").strip() or f"exit {proc.returncode}"
        raise MacScriptError(err)
    return (proc.stdout or "").strip()
