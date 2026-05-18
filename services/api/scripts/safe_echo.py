#!/usr/bin/env python3
"""
Safe echo helper for automation demos.

WHY: lets beginners verify `OMNIBOARD_AUTOMATION_ALLOWED_COMMANDS` includes
`python3` so `POST /automation/safe-command` can execute this script with arguments
without touching arbitrary shells.
"""

from __future__ import annotations

import sys


def main() -> None:
    print(" ".join(sys.argv[1:]))


if __name__ == "__main__":
    main()
