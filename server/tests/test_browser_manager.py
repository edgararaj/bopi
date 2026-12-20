import asyncio
from pathlib import Path
from unittest.mock import AsyncMock, Mock, call

import pytest

import app.browser.manager as browser_manager


@pytest.mark.parametrize(
    ("headless", "debug", "expected_viewport", "expect_kiosk"),
    [
        (False, False, None, True),
        (False, True, {"width": 1280, "height": 720}, False),
        (True, False, {"width": 1280, "height": 720}, False),
    ],
)
def test_start_uses_debug_setting_for_visible_window_mode(
    tmp_path: Path,
    monkeypatch,
    headless: bool,
    debug: bool,
    expected_viewport: dict | None,
    expect_kiosk: bool,
):
    profile_dir = tmp_path / "profile"
    profile_dir.mkdir()
    cdp_session = Mock(
        send=AsyncMock(side_effect=[
            {"windowId": 17, "bounds": {"windowState": "normal"}},
            None,
            {"windowId": 17, "bounds": {"windowState": "fullscreen"}},
        ]),
        detach=AsyncMock(),
    )
    context = Mock(
        pages=[],
        new_page=AsyncMock(return_value=Mock()),
        new_cdp_session=AsyncMock(return_value=cdp_session),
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
    monkeypatch.setattr(browser_manager, "HEADLESS", headless)
    monkeypatch.setattr(browser_manager, "DEBUG", debug)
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
    assert launch.kwargs["headless"] is headless
    assert launch.kwargs["viewport"] == expected_viewport
    assert ("--kiosk" in launch.kwargs["args"]) is expect_kiosk
    assert "--profile-directory=Profile 1" in launch.kwargs["args"]
    assert launch.kwargs["ignore_default_args"] == ["--disable-extensions"]
    if expect_kiosk:
        context.new_cdp_session.assert_awaited_once_with(manager.page)
        assert cdp_session.send.await_args_list == [
            call("Browser.getWindowForTarget"),
            call(
                "Browser.setWindowBounds",
                {
                    "windowId": 17,
                    "bounds": {"windowState": "fullscreen"},
                },
            ),
            call("Browser.getWindowForTarget"),
        ]
        cdp_session.detach.assert_awaited_once()
    else:
        context.new_cdp_session.assert_not_awaited()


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


def test_start_cleans_up_if_fullscreen_cannot_be_set(tmp_path: Path, monkeypatch):
    profile_dir = tmp_path / "profile"
    profile_dir.mkdir()
    cdp_session = Mock(
        send=AsyncMock(side_effect=[
            {"windowId": 17, "bounds": {"windowState": "normal"}},
            None,
            {"windowId": 17, "bounds": {"windowState": "normal"}},
        ]),
        detach=AsyncMock(),
    )
    context = Mock(
        pages=[],
        new_page=AsyncMock(return_value=Mock()),
        new_cdp_session=AsyncMock(return_value=cdp_session),
        set_default_timeout=Mock(),
        set_default_navigation_timeout=Mock(),
        close=AsyncMock(),
    )
    playwright = Mock(
        chromium=Mock(launch_persistent_context=AsyncMock(return_value=context)),
        stop=AsyncMock(),
    )
    start_playwright = AsyncMock(return_value=playwright)

    monkeypatch.setattr(browser_manager, "BROWSER_PROFILE_DIR", profile_dir)
    monkeypatch.setattr(browser_manager, "BROWSER_PROFILE_NAME", "")
    monkeypatch.setattr(browser_manager, "CHROMIUM_EXECUTABLE_PATH", "/usr/bin/chromium")
    monkeypatch.setattr(browser_manager, "HEADLESS", False)
    monkeypatch.setattr(browser_manager, "DEBUG", False)
    monkeypatch.setattr(
        browser_manager,
        "async_playwright",
        Mock(return_value=Mock(start=start_playwright)),
    )

    manager = browser_manager.BrowserManager()
    with pytest.raises(RuntimeError, match="did not enter fullscreen"):
        asyncio.run(manager.start())

    context.close.assert_awaited_once()
    playwright.stop.assert_awaited_once()
    assert manager.context is None
    assert manager.playwright is None
    assert manager.page is None
    assert not manager._started


def test_ensure_page_reinitializes_disconnected_browser():
    restarted_page = Mock()
    browser = Mock(is_connected=Mock(return_value=False))
    manager = browser_manager.BrowserManager()
    manager._started = True
    manager.context = Mock(browser=browser)
    manager.page = Mock(is_closed=Mock(return_value=False))
    manager.reinitialize = AsyncMock(return_value=restarted_page)

    page = asyncio.run(manager.ensure_page())

    manager.reinitialize.assert_awaited_once_with()
    assert page is restarted_page
