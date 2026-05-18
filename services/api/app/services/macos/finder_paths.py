"""
Resolve user folder phrases under configured Finder allow-roots.
"""

from __future__ import annotations

from pathlib import Path
from typing import List, Optional

from app.core.config import get_settings
from app.core.tier_c import FOLDER_VOICE_ALIASES


class FinderPathError(Exception):
    """Path is outside allow-listed roots or invalid."""


def normalize_folder_phrase(raw: str) -> str:
    key = (raw or "").strip().lower()
    if key in FOLDER_VOICE_ALIASES:
        return FOLDER_VOICE_ALIASES[key]
    return (raw or "").strip()


def _allowed_roots() -> List[Path]:
    return get_settings().finder_allowed_roots_resolved


def resolve_finder_path(user_path: str) -> Path:
    """
    Map phrases like ``Documents/Projects`` to a path under allow-listed roots.
    """
    raw = (user_path or "").strip()
    if not raw:
        raise FinderPathError("path is required")

    roots = _allowed_roots()
    if not roots:
        raise FinderPathError("No Finder roots configured (OMNIBOARD_FINDER_ALLOWED_ROOTS)")

    home = Path.home()
    phrase = normalize_folder_phrase(raw)
    if not phrase:
        candidate = home
    elif phrase.startswith("~"):
        candidate = Path(phrase).expanduser()
    elif phrase.startswith("/"):
        raise FinderPathError("Absolute paths are not allowed — use Documents, Downloads, etc.")
    else:
        parts = Path(phrase).parts
        head = parts[0] if parts else phrase
        tail = Path(*parts[1:]) if len(parts) > 1 else Path()
        head_norm = normalize_folder_phrase(head) or head
        if head_norm in {"", "Home"} or head_norm.lower() == "home":
            candidate = home / tail
        else:
            candidate = home / head_norm / tail

    resolved = candidate.resolve()
    for root in roots:
        root_resolved = root.resolve()
        try:
            resolved.relative_to(root_resolved)
            if resolved.exists():
                return resolved
            if resolved.parent.exists():
                return resolved
            raise FinderPathError(f"Path does not exist: {resolved}")
        except ValueError:
            continue
    raise FinderPathError(
        "Path is outside allowed Finder roots — adjust OMNIBOARD_FINDER_ALLOWED_ROOTS."
    )


def pick_root_for_listing() -> Optional[Path]:
    roots = _allowed_roots()
    return roots[0] if roots else None
