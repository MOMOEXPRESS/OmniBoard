"""Host platform hints for inference backend selection."""

from __future__ import annotations

import platform
import sys


def machine() -> str:
    return (platform.machine() or "").lower()


def is_apple_silicon() -> bool:
    return sys.platform == "darwin" and machine() in {"arm64", "aarch64"}


def is_intel_mac() -> bool:
    return sys.platform == "darwin" and machine() in {"x86_64", "amd64", "i386"}


def inference_platform_label() -> str:
    if is_apple_silicon():
        return "apple_silicon"
    if is_intel_mac():
        return "intel_mac"
    if sys.platform == "darwin":
        return "macos_other"
    return sys.platform
