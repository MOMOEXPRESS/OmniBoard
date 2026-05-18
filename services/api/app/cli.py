#!/usr/bin/env python3
"""Omniboard CLI — skill sync, doctor hints."""

from __future__ import annotations

import argparse
import json
import sys


def cmd_skill_sync_openclaw() -> int:
    from app.skills.manager import get_skill_manager

    mgr = get_skill_manager()
    path = mgr.sync_openclaw_index()
    stats = mgr.stats()
    print(json.dumps({"ok": True, "cache_path": str(path), "stats": stats}, indent=2))
    return 0


def cmd_doctor() -> int:
    from app.services import llm_runtime, mlx_lm_service
    from app.core.platform import inference_platform_label, is_intel_mac

    print("platform:", inference_platform_label())
    print("active_engine:", llm_runtime.active_engine_name())
    reason = llm_runtime.inference_fallback_reason()
    if reason:
        print("note:", reason)
    if is_intel_mac():
        print("intel_mac: use Ollama — ollama pull llama3.1:8b")
    elif mlx_lm_service.mlx_available():
        print("mlx: mlx-lm installed")
    else:
        print("mlx: pip install mlx-lm  (Apple Silicon only)")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="omniboard")
    sub = parser.add_subparsers(dest="command")

    skill = sub.add_parser("skill")
    skill_sub = skill.add_subparsers(dest="skill_cmd")
    sync = skill_sub.add_parser("sync")
    sync_sub = sync.add_subparsers(dest="source")
    sync_sub.add_parser("openclaw")

    sub.add_parser("doctor")

    args = parser.parse_args(argv)
    if args.command == "skill" and args.skill_cmd == "sync" and args.source == "openclaw":
        return cmd_skill_sync_openclaw()
    if args.command == "doctor":
        return cmd_doctor()
    parser.print_help()
    return 1


if __name__ == "__main__":
    sys.exit(main())
