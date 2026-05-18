"""
Tier C — Finder folders and installed-app discovery (path allow-list).
"""

from __future__ import annotations

from pathlib import Path

# Voice / shorthand → folder name under an allowed root (lowercase keys).
FOLDER_VOICE_ALIASES: dict[str, str] = {
    "documents": "Documents",
    "document": "Documents",
    "my documents": "Documents",
    "downloads": "Downloads",
    "download": "Downloads",
    "my downloads": "Downloads",
    "desktop": "Desktop",
    "my desktop": "Desktop",
    "home": "",
    "my home": "",
    "home folder": "",
}

TIER_C_SHIPPED_TOOLS: tuple[str, ...] = (
    "finder_open_path",
    "finder_list",
    "list_installed_apps",
    "launch_installed_app",
)


def default_finder_roots_csv() -> str:
    home = Path.home()
    return ",".join(
        str(p)
        for p in (
            home / "Documents",
            home / "Downloads",
            home / "Desktop",
            home,
        )
    )
