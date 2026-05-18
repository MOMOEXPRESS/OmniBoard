"""
macOS-safe frontmost application name (public AppleScript surface only).

No window titles, no Accessibility TCC beyond what `osascript` inherits from
the API process. All calls are wrapped, timed out, and intended for coarse UX
context only.
"""

from __future__ import annotations

import logging
import subprocess
import sys
from typing import Optional

logger = logging.getLogger(__name__)

_APPLESCRIPT = 'tell application "System Events" to get name of first application process whose frontmost is true'


def fetch_frontmost_app_name(*, timeout_sec: float = 1.5) -> Optional[str]:
    if sys.platform != "darwin":
        return None
    try:
        proc = subprocess.run(
            ["osascript", "-e", _APPLESCRIPT],
            capture_output=True,
            text=True,
            timeout=timeout_sec,
            check=False,
        )
        if proc.returncode != 0:
            logger.debug("frontmost_osascript_nonzero code=%s stderr=%s", proc.returncode, proc.stderr[:200])
            return None
        name = (proc.stdout or "").strip()
        return name or None
    except Exception:  # noqa: BLE001
        logger.exception("frontmost_fetch_failed")
        return None
