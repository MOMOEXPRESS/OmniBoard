"""
Discover .app bundles under standard macOS application folders.
"""

from __future__ import annotations

import difflib
import logging
import subprocess
import sys
from functools import lru_cache
from pathlib import Path
from typing import List, Optional, Tuple

logger = logging.getLogger(__name__)

_APP_DIRS: tuple[Path, ...] = (
    Path("/Applications"),
    Path("/System/Applications"),
    Path.home() / "Applications",
)


@lru_cache(maxsize=1)
def list_installed_apps(*, limit: int = 200) -> Tuple[str, ...]:
    """Return sorted unique app display names (bundle stems)."""
    if sys.platform != "darwin":
        return ()
    names: set[str] = set()
    lim = max(1, min(int(limit), 500))
    for root in _APP_DIRS:
        if not root.is_dir():
            continue
        try:
            for entry in root.iterdir():
                if not entry.suffix == ".app" or not entry.is_dir():
                    continue
                names.add(entry.stem)
                if len(names) >= lim:
                    break
        except OSError:
            logger.debug("installed_apps_scan_skip root=%s", root, exc_info=True)
        if len(names) >= lim:
            break
    return tuple(sorted(names, key=str.lower))


def find_app_bundle(name: str) -> Optional[Path]:
    """Resolve display name to a .app bundle under allowed directories."""
    if sys.platform != "darwin":
        return None
    needle = (name or "").strip()
    if not needle:
        return None
    for root in _APP_DIRS:
        if not root.is_dir():
            continue
        exact = root / f"{needle}.app"
        if exact.is_dir():
            return exact.resolve()
        for entry in root.iterdir():
            if entry.suffix == ".app" and entry.stem.lower() == needle.lower():
                return entry.resolve()
    return None


def resolve_installed_app(raw: str) -> tuple[Optional[str], float]:
    """Fuzzy match `raw` against installed app names."""
    apps = list(list_installed_apps())
    if not apps:
        return None, 0.0
    name = (raw or "").strip()
    if not name:
        return None, 0.0
    lower_map = {a.lower(): a for a in apps}
    if name.lower() in lower_map:
        return lower_map[name.lower()], 1.0
    matches = difflib.get_close_matches(name, apps, n=1, cutoff=0.72)
    if matches:
        ratio = difflib.SequenceMatcher(None, name.lower(), matches[0].lower()).ratio()
        return matches[0], max(0.75, ratio)
    return None, 0.0


def _bundle_in_allowed_dir(bundle: Path) -> bool:
    resolved = bundle.resolve()
    for root in _APP_DIRS:
        if not root.is_dir():
            continue
        try:
            resolved.relative_to(root.resolve())
            return True
        except ValueError:
            continue
    return False


def launch_installed_app(app_name: str, *, timeout_sec: float = 8.0) -> str:
    bundle = find_app_bundle(app_name)
    if bundle is None:
        raise ValueError(f"Installed app not found: {app_name}")
    if not _bundle_in_allowed_dir(bundle):
        raise ValueError("App bundle outside allowed application directories")

    proc = subprocess.run(
        ["open", str(bundle)],
        capture_output=True,
        text=True,
        timeout=timeout_sec,
        shell=False,
    )
    if proc.returncode != 0:
        err = (proc.stderr or proc.stdout or "").strip() or f"exit {proc.returncode}"
        raise RuntimeError(err)
    return str(bundle)
