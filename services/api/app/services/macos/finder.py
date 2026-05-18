"""
Finder — open folders and list directory contents (allow-listed paths only).
"""

from __future__ import annotations

import logging
import subprocess
import sys
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import List

from app.services.macos.finder_paths import FinderPathError, resolve_finder_path
from app.services.macos.scripting import MacScriptError, require_macos

logger = logging.getLogger(__name__)


@dataclass
class FinderEntry:
    name: str
    kind: str  # file | directory

    def to_dict(self) -> dict:
        return asdict(self)


def open_in_finder(path: str) -> str:
    require_macos()
    resolved = resolve_finder_path(path)
    proc = subprocess.run(
        ["open", str(resolved)],
        capture_output=True,
        text=True,
        timeout=10.0,
        shell=False,
    )
    if proc.returncode != 0:
        err = (proc.stderr or proc.stdout or "").strip() or f"exit {proc.returncode}"
        raise MacScriptError(err)
    return str(resolved)


def list_folder(*, path: str, limit: int = 40) -> List[FinderEntry]:
    require_macos()
    resolved = resolve_finder_path(path)
    if not resolved.is_dir():
        raise FinderPathError(f"Not a directory: {resolved}")
    lim = max(1, min(int(limit), 100))
    entries: List[FinderEntry] = []
    try:
        children = sorted(resolved.iterdir(), key=lambda p: (not p.is_dir(), p.name.lower()))
    except OSError as exc:
        raise MacScriptError(str(exc)) from exc
    for child in children[:lim]:
        if child.name.startswith("."):
            continue
        kind = "directory" if child.is_dir() else "file"
        entries.append(FinderEntry(name=child.name, kind=kind))
    return entries


def format_listing_reply(entries: List[FinderEntry], *, folder_label: str) -> str:
    if not entries:
        return f"**{folder_label}** is empty (or only hidden items)."
    dirs = sum(1 for e in entries if e.kind == "directory")
    files = len(entries) - dirs
    lines = [f"**{folder_label}** — {dirs} folder(s), {files} file(s) (showing up to {len(entries)}):"]
    for i, ent in enumerate(entries, start=1):
        tag = "📁" if ent.kind == "directory" else "📄"
        lines.append(f"{i}. {tag} {ent.name}")
    return "\n".join(lines)
