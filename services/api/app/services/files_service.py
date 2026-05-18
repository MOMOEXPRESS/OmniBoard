"""
Safe, bounded file operations for the `/files/*` API.

WHY: every path is resolved under an allowed workspace root so `../` cannot
escape the sandbox.
"""

from __future__ import annotations

import os
import shutil
from dataclasses import dataclass
from pathlib import Path
from typing import List

from app.core.config import get_settings


class FilesServiceError(Exception):
    """Raised when a path escapes the workspace or inputs are invalid."""


def _ensure_under_root(root: Path, candidate: Path) -> Path:
    root_resolved = root.resolve()
    final = candidate.resolve()
    try:
        final.relative_to(root_resolved)
    except ValueError as exc:
        raise FilesServiceError("Path escapes workspace root") from exc
    return final


def resolve_workspace_subpath(relative: str | None) -> Path:
    """
    Resolve a user-provided relative path under the configured workspace.

    Empty string resolves to the workspace root itself.
    """
    settings = get_settings()
    root = settings.files_workspace_resolved
    rel = (relative or ".").strip() or "."
    if rel.startswith("/"):
        raise FilesServiceError("Absolute paths are not allowed")
    candidate = (root / rel).resolve()
    return _ensure_under_root(root, candidate)


def search_files(*, subpath: str | None, pattern: str, max_results: int = 200) -> List[str]:
    """Recursive filename match (case-insensitive substring) under `subpath`."""
    if max_results <= 0 or max_results > 2000:
        raise FilesServiceError("max_results must be between 1 and 2000")
    base = resolve_workspace_subpath(subpath)
    needle = pattern.lower()
    matches: List[str] = []
    for dirpath, _, filenames in os.walk(base):
        for name in filenames:
            if needle in name.lower():
                matches.append(str(Path(dirpath, name).resolve()))
                if len(matches) >= max_results:
                    return matches
    return matches


@dataclass
class OrganizePreview:
    moves: List[tuple[str, str]]


def organize_by_extension(*, subpath: str | None, dry_run: bool) -> OrganizePreview:
    """
    Move loose files into child folders named by lowercase extension.

    Skips directories and hidden files; collisions get a numeric suffix.
    """
    settings = get_settings()
    root = settings.files_workspace_resolved
    base = resolve_workspace_subpath(subpath)
    moves: List[tuple[str, str]] = []
    for entry in sorted(base.iterdir(), key=lambda p: p.name.lower()):
        if not entry.is_file():
            continue
        if entry.name.startswith("."):
            continue
        ext = entry.suffix.lower().lstrip(".") or "no_extension"
        target_dir = _ensure_under_root(root, base / ext)
        target_dir.mkdir(parents=True, exist_ok=True)
        dest = _unique_destination(target_dir / entry.name)
        moves.append((str(entry), str(dest)))
        if not dry_run:
            shutil.move(str(entry), str(dest))
    return OrganizePreview(moves=moves)


def _unique_destination(dest: Path) -> Path:
    if not dest.exists():
        return dest
    stem = dest.stem
    suffix = dest.suffix
    parent = dest.parent
    for i in range(1, 10_000):
        candidate = parent / f"{stem}__{i}{suffix}"
        if not candidate.exists():
            return candidate
    raise FilesServiceError("Unable to allocate unique destination name")
