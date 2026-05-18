"""Unit tests for cross-platform app launch + open URL (mocked on non-macOS CI)."""

from __future__ import annotations

from unittest.mock import ANY, MagicMock, patch

import pytest

from app.services import automation as au


def test_normalize_macos_app_name_rejects_path() -> None:
    with pytest.raises(au.AutomationError, match="not a path"):
        au._normalize_macos_app_name("/Applications/Safari.app")


def test_normalize_macos_app_name_rejects_flag_like() -> None:
    with pytest.raises(au.AutomationError, match="CLI flag"):
        au._normalize_macos_app_name("-n")


def test_launch_desktop_app_macos_open_a() -> None:
    fake_settings = MagicMock()
    fake_settings.allowed_app_ids = ["Calculator", "Safari"]

    completed = MagicMock()
    completed.returncode = 0
    completed.stderr = ""
    completed.stdout = ""

    with patch.object(au.sys, "platform", "darwin"):
        with patch.object(au, "get_settings", return_value=fake_settings):
            with patch.object(au, "_which", return_value="/usr/bin/open"):
                with patch.object(au.subprocess, "run", return_value=completed) as mock_run:
                    out = au.launch_desktop_app("calculator")
                    assert out == "launched-open-a"
                    mock_run.assert_called_once_with(
                        ["/usr/bin/open", "-a", "Calculator"],
                        capture_output=True,
                        text=True,
                        timeout=8.0,
                        shell=False,
                        env=ANY,
                    )


def test_open_url_macos_uses_open() -> None:
    completed = MagicMock(returncode=0, stderr="", stdout="")
    with patch.object(au.sys, "platform", "darwin"):
        with patch.object(au, "_which", return_value="/usr/bin/open"):
            with patch.object(au.subprocess, "run", return_value=completed) as mock_run:
                out = au.open_url("https://example.com")
                assert out == "opened-open"
    mock_run.assert_called_once_with(
        ["/usr/bin/open", "https://example.com"],
        capture_output=True,
        text=True,
        timeout=8.0,
        shell=False,
    )
