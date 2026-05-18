"""
Maps.app via URL schemes (no AppleScript permission needed).
"""

from __future__ import annotations

import json
import subprocess
import urllib.parse
from typing import Optional

from app.services.macos.scripting import MacScriptError, require_macos


def open_maps(*, query: Optional[str] = None, address: Optional[str] = None) -> str:
    """Open Maps to a search query or address."""
    require_macos()
    term = (query or address or "").strip()
    if not term:
        raise MacScriptError("maps_open requires query or address")
    url = "http://maps.apple.com/?" + urllib.parse.urlencode({"q": term})
    subprocess.run(["open", url], check=True, timeout=10.0)
    return f"Opened Maps for {term!r}."


def open_directions(
    *,
    destination: str,
    origin: Optional[str] = None,
    mode: str = "d",
) -> str:
    """
    Open directions in Maps. mode: d=driving, w=walking, r=transit.
    """
    require_macos()
    dest = destination.strip()
    if not dest:
        raise MacScriptError("maps_directions requires destination")
    params: dict[str, str] = {"daddr": dest, "dirflg": mode[:1] or "d"}
    if origin and origin.strip():
        params["saddr"] = origin.strip()
    url = "http://maps.apple.com/?" + urllib.parse.urlencode(params)
    subprocess.run(["open", url], check=True, timeout=10.0)
    detail = f"directions to {dest}"
    if origin:
        detail = f"directions from {origin.strip()} to {dest}"
    return f"Opened Maps with {detail}."


def maps_tool_result(ok: bool, *, detail: str = "", error: str = "") -> str:
    return json.dumps({"ok": ok, "detail": detail, "error": error})
