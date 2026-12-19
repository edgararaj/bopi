import asyncio
from pathlib import Path
from unittest.mock import AsyncMock, Mock

import pytest

import app.browser.manager as browser_manager


def test_start_uses_configured_chromium_and_profile(tmp_path: Path, monkeypatch):
    profile_dir = tmp_path / "profile"
    profile_dir.mkdir()
    context = Mock(
        pages=[],
        new_page=AsyncMock(return_value=Mock()),
        set_default_timeout=Mock(),
        set_default_navigation_timeout=Mock(),
        close=AsyncMock(),
    )
    chromium = Mock(launch_persistent_context=AsyncMock(return_value=context))
    playwright = Mock(chromium=chromium, stop=AsyncMock())
    start_playwright = AsyncMock(return_value=playwright)
    executable = "/usr/bin/chromium"

    monkeypatch.setattr(browser_manager, "BROWSER_PROFILE_DIR", profile_dir)
    monkeypatch.setattr(browser_manager, "BROWSER_PROFILE_NAME", "Profile 1")
    monkeypatch.setattr(browser_manager, "CHROMIUM_EXECUTABLE_PATH", executable)
    monkeypatch.setattr(browser_manager, "HEADLESS", False)
    monkeypatch.setattr(
        browser_manager,
        "async_playwright",
        Mock(return_value=Mock(start=start_playwright)),
    )

    manager = browser_manager.BrowserManager()
    asyncio.run(manager.start())

    launch = chromium.launch_persistent_context.await_args
    assert launch.args[0] == str(profile_dir)
    assert launch.kwargs["executable_path"] == executable
    assert launch.kwargs["headless"] is False
    assert "--profile-directory=Profile 1" in launch.kwargs["args"]
    assert launch.kwargs["ignore_default_args"] == ["--disable-extensions"]


def test_clear_profile_refuses_custom_profile(tmp_path: Path, monkeypatch):
    profile_dir = tmp_path / "custom-profile"
    profile_dir.mkdir()
    marker = profile_dir / "keep.txt"
    marker.write_text("custom profile data", encoding="utf-8")

    monkeypatch.setattr(browser_manager, "BROWSER_PROFILE_DIR", profile_dir)
    monkeypatch.setattr(browser_manager, "DEFAULT_BROWSER_PROFILE_DIR", tmp_path / "default")
    monkeypatch.setattr(browser_manager, "BROWSER_PROFILE_NAME", "Profile 1")

    with pytest.raises(RuntimeError, match="custom Chromium profile"):
        asyncio.run(browser_manager.BrowserManager().clear_profile())

    assert marker.exists()
