import asyncio
import logging
import os
import shutil
import socket
from pathlib import Path
from typing import Awaitable, Callable
from urllib.parse import urlparse

from playwright.async_api import (
    async_playwright,
    BrowserContext,
    Page,
    Playwright,
    Error as PlaywrightError,
    TimeoutError as PlaywrightTimeoutError,
)

from app.config import (
    ALLOWED_NAVIGATION_DOMAINS,
    DEFAULT_BROWSER_PROFILE_DIR,
    BROWSER_PROFILE_DIR,
    BROWSER_PROFILE_NAME,
    CHROMIUM_EXECUTABLE_PATH,
    DEFAULT_ACTION_TIMEOUT_MS,
    DEFAULT_NAVIGATION_TIMEOUT_MS,
    DEBUG,
    HEADLESS,
    USER_AGENT,
    UBLOCK_EXTENSION_DIR,
)

logger = logging.getLogger(__name__)

# Files Chromium leaves in the user-data dir while it owns the profile.
_PROFILE_LOCK_FILES = ("SingletonLock", "SingletonCookie", "SingletonSocket")


class BrowserManager:
    def __init__(self):
        self.playwright: Playwright | None = None
        self.context: BrowserContext | None = None
        self.page: Page | None = None

        # Incremented every time a fresh browser is launched. Callers can compare
        # it before/after a failure to know whether the page state was lost.
        self.generation = 0

        # Called (inside start()) with every newly created context, so listeners,
        # tracing, etc. are re-attached after a restart. It must NOT call
        # start()/close()/ensure_page() on this manager.
        self.on_context_created: Callable[[BrowserContext], Awaitable[None]] | None = None

        self._lock = asyncio.Lock()          # guards start() / close()
        self._restart_lock = asyncio.Lock()  # serialises reinitialize()
        self._started = False
        self._crashed = False                # set when the context's "close" event fires

    # ------------------------------------------------------------------ start

    async def start(self):
        async with self._lock:
            if self._started and not self._crashed:
                return
            # Leftovers from a dead browser: clean them up instead of leaking them.
            if self.context is not None or self.playwright is not None:
                await self._close_resources()

            if BROWSER_PROFILE_DIR.resolve() == DEFAULT_BROWSER_PROFILE_DIR.resolve():
                BROWSER_PROFILE_DIR.mkdir(parents=True, exist_ok=True)
            elif not BROWSER_PROFILE_DIR.is_dir():
                raise RuntimeError(
                    f"Configured Chromium user-data directory does not exist: {BROWSER_PROFILE_DIR}"
                )
            try:
                self._remove_stale_profile_locks()
                self.playwright = await async_playwright().start()
                browser_args = ["--disable-dev-shm-usage", "--no-sandbox"]
                if not HEADLESS and not DEBUG:
                    browser_args.append("--kiosk")
                if UBLOCK_EXTENSION_DIR and (Path(UBLOCK_EXTENSION_DIR) / "manifest.json").is_file():
                    browser_args += [
                        f"--disable-extensions-except={UBLOCK_EXTENSION_DIR}",
                        f"--load-extension={UBLOCK_EXTENSION_DIR}",
                    ]
                else:
                    print(f"Warning: uBlock extension not found at {UBLOCK_EXTENSION_DIR!r}, starting without it")

                if BROWSER_PROFILE_NAME:
                    browser_args.append(f"--profile-directory={BROWSER_PROFILE_NAME}")

                context = await self.playwright.chromium.launch_persistent_context(
                    str(BROWSER_PROFILE_DIR),
                    headless=HEADLESS,
                    executable_path=CHROMIUM_EXECUTABLE_PATH,
                    no_viewport=True,
                    user_agent=USER_AGENT,
                    accept_downloads=True,
                    ignore_default_args=["--disable-extensions"],
                    args=browser_args,
                )
                self.context = context
                self._crashed = False
                context.on("close", lambda *_: self._on_context_closed(context))
                context.set_default_timeout(DEFAULT_ACTION_TIMEOUT_MS)
                context.set_default_navigation_timeout(DEFAULT_NAVIGATION_TIMEOUT_MS)

                if self.on_context_created is not None:
                    try:
                        await self.on_context_created(context)
                    except Exception as exc:
                        logger.warning("on_context_created hook failed: %s", exc)

                self.page = context.pages[0] if context.pages else await context.new_page()
                self.generation += 1
                await self.ensure_kiosk_mode()
                self._started = True
            except BaseException:
                await self._close_resources()
                raise

    def _on_context_closed(self, context: BrowserContext) -> None:
        # Only react to the context we currently own; _close_resources() detaches
        # self.context before closing, so our own shutdowns are ignored here.
        if context is self.context:
            logger.warning("browser context was closed unexpectedly")
            self._crashed = True

    @staticmethod
    def _remove_stale_profile_locks() -> None:
        """Remove Chromium's profile lock files if the process that owned them is gone."""
        lock = BROWSER_PROFILE_DIR / "SingletonLock"
        if os.name != "posix" or not os.path.lexists(lock):
            return
        stale = True
        try:
            # SingletonLock is a symlink whose target looks like "<hostname>-<pid>"
            host, _, pid_text = os.readlink(lock).rpartition("-")
            pid = int(pid_text)
            if host == socket.gethostname():
                try:
                    os.kill(pid, 0)
                except ProcessLookupError:
                    pass
                except PermissionError:
                    stale = False
                else:
                    stale = False
        except (OSError, ValueError):
            pass
        if not stale:
            return
        for name in _PROFILE_LOCK_FILES:
            try:
                (BROWSER_PROFILE_DIR / name).unlink()
            except OSError:
                pass
        logger.info("removed stale Chromium profile lock")

    # ----------------------------------------------------------- window size

    async def ensure_kiosk_mode(self) -> None:
        if HEADLESS or DEBUG:
            return
        await self._set_window_fullscreen()

    async def _set_window_fullscreen(self) -> None:
        if self.context is None or self.page is None or self.page.is_closed():
            raise RuntimeError("browser context is unavailable")

        session = await self.context.new_cdp_session(self.page)
        try:
            window = await session.send("Browser.getWindowForTarget")
            if window.get("bounds", {}).get("windowState") != "fullscreen":
                await session.send(
                    "Browser.setWindowBounds",
                    {
                        "windowId": window["windowId"],
                        "bounds": {"windowState": "fullscreen"},
                    },
                )
                window = await session.send("Browser.getWindowForTarget")
                if window.get("bounds", {}).get("windowState") != "fullscreen":
                    raise RuntimeError("Chromium window did not enter fullscreen mode")
        finally:
            try:
                await session.detach()
            except PlaywrightError:
                pass

    # ------------------------------------------------------------ page access

    async def ensure_page(self) -> Page:
        """Return a usable page, restarting the browser if it died."""
        if not self._started or self._crashed or self.context is None:
            return await self.reinitialize()
        try:
            if self.page is None or self.page.is_closed():
                open_pages = [p for p in self.context.pages if not p.is_closed()]
                self.page = open_pages[-1] if open_pages else await self.context.new_page()
            return self.page
        except (PlaywrightError, RuntimeError):
            return await self.reinitialize()

    async def ensure_healthy(self) -> Page:
        """Like ensure_page(), but also proves the browser answers. Use it at the
        start of a flow and when recovering from a failure."""
        page = await self.ensure_page()
        try:
            await asyncio.wait_for(page.evaluate("1"), timeout=5)
            return page
        except (PlaywrightError, asyncio.TimeoutError) as exc:
            logger.warning("browser failed liveness probe, restarting: %s", exc)
            return await self.reinitialize()

    async def reinitialize(self) -> Page:
        seen = self.generation
        async with self._restart_lock:
            # Someone else restarted the browser while we waited for the lock.
            if (
                self.generation != seen
                and self._started
                and not self._crashed
                and self.page is not None
                and not self.page.is_closed()
            ):
                return self.page

            last_error: Exception | None = None
            for attempt in range(1, 4):
                try:
                    await self.close()
                    await self.start()
                    if self.page is None:
                        raise RuntimeError("browser started without a page")
                    return self.page
                except Exception as exc:
                    last_error = exc
                    logger.warning("browser restart attempt %d failed: %s", attempt, exc)
                    await asyncio.sleep(attempt)
            raise RuntimeError(f"browser could not be restarted: {last_error}") from last_error

    # ---------------------------------------------------------------- closing

    async def close(self):
        async with self._lock:
            await self._close_resources()

    async def _close_resources(self):
        """Tear everything down. Never raises: closing an already-dead browser
        is expected (that is exactly when this runs)."""
        context, self.context = self.context, None
        playwright, self.playwright = self.playwright, None
        self.page = None
        self._started = False
        self._crashed = False
        if context is not None:
            try:
                await asyncio.wait_for(context.close(), timeout=10)
            except Exception as exc:
                logger.info("ignoring error while closing context: %s", exc)
        if playwright is not None:
            try:
                await asyncio.wait_for(playwright.stop(), timeout=10)
            except Exception as exc:
                logger.info("ignoring error while stopping playwright: %s", exc)

    async def clear_profile(self):
        if (
            BROWSER_PROFILE_DIR.resolve() != DEFAULT_BROWSER_PROFILE_DIR.resolve()
            or BROWSER_PROFILE_NAME not in {"", "Default"}
        ):
            raise RuntimeError(
                "Clearing a custom Chromium profile through the API is disabled"
            )
        await self.close()
        if BROWSER_PROFILE_DIR.exists():
            for path in BROWSER_PROFILE_DIR.iterdir():
                if path.is_dir():
                    shutil.rmtree(path)
                else:
                    path.unlink()
        await self.start()

    # ---------------------------------------------------------------- helpers

    def validate_url(self, url: str) -> str:
        parsed = urlparse(url)
        if parsed.scheme not in {"http", "https"} or not parsed.hostname:
            raise ValueError("open URL must use http or https")
        if ALLOWED_NAVIGATION_DOMAINS:
            host = parsed.hostname.lower().rstrip(".")
            allowed = any(host == domain or host.endswith("." + domain) for domain in ALLOWED_NAVIGATION_DOMAINS)
            if not allowed:
                raise ValueError("URL domain is not allowed")
        return url

    async def wait_for_ready(self, page: Page) -> None:
        try:
            await page.wait_for_load_state("domcontentloaded")
        except PlaywrightTimeoutError:
            pass
        await page.wait_for_function(
            """() => {
              const ready = document.readyState;
              if (ready === 'complete' || ready === 'interactive') return true;
              return false;
            }""",
            timeout=DEFAULT_ACTION_TIMEOUT_MS,
        )