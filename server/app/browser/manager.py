import asyncio
from urllib.parse import urlparse
from playwright.async_api import async_playwright, BrowserContext, Page, Playwright, TimeoutError as PlaywrightTimeoutError
from pathlib import Path

from app.config import (
    ALLOWED_NAVIGATION_DOMAINS,
    DEFAULT_BROWSER_PROFILE_DIR,
    BROWSER_PROFILE_DIR,
    BROWSER_PROFILE_NAME,
    CHROMIUM_EXECUTABLE_PATH,
    DEFAULT_ACTION_TIMEOUT_MS,
    DEFAULT_NAVIGATION_TIMEOUT_MS,
    HEADLESS,
    USER_AGENT,
    VIEWPORT_HEIGHT,
    VIEWPORT_WIDTH,
    UBLOCK_EXTENSION_DIR
)


class BrowserManager:
    def __init__(self):
        self.playwright: Playwright | None = None
        self.context: BrowserContext | None = None
        self.page: Page | None = None
        self._lock = asyncio.Lock()
        self._started = False

    async def start(self):
        async with self._lock:
            if self._started:
                return
            if BROWSER_PROFILE_DIR.resolve() == DEFAULT_BROWSER_PROFILE_DIR.resolve():
                BROWSER_PROFILE_DIR.mkdir(parents=True, exist_ok=True)
            elif not BROWSER_PROFILE_DIR.is_dir():
                raise RuntimeError(
                    f"Configured Chromium user-data directory does not exist: {BROWSER_PROFILE_DIR}"
                )
            self.playwright = await async_playwright().start()
            browser_args = ["--disable-dev-shm-usage", "--no-sandbox"]
            if UBLOCK_EXTENSION_DIR and (Path(UBLOCK_EXTENSION_DIR) / "manifest.json").is_file():
                browser_args += [
                    f"--disable-extensions-except={UBLOCK_EXTENSION_DIR}",
                    f"--load-extension={UBLOCK_EXTENSION_DIR}",
                ]
            else:
                print(f"Warning: uBlock extension not found at {UBLOCK_EXTENSION_DIR!r}, starting without it")

            if BROWSER_PROFILE_NAME:
                browser_args.append(f"--profile-directory={BROWSER_PROFILE_NAME}")
            self.context = await self.playwright.chromium.launch_persistent_context(
                str(BROWSER_PROFILE_DIR),
                headless=HEADLESS,
                executable_path=CHROMIUM_EXECUTABLE_PATH,
                viewport={"width": VIEWPORT_WIDTH, "height": VIEWPORT_HEIGHT},
                user_agent=USER_AGENT,
                accept_downloads=True,
                ignore_default_args=["--disable-extensions"],
                args=browser_args,
            )
            self.context.set_default_timeout(DEFAULT_ACTION_TIMEOUT_MS)
            self.context.set_default_navigation_timeout(DEFAULT_NAVIGATION_TIMEOUT_MS)
            self.page = self.context.pages[0] if self.context.pages else await self.context.new_page()
            self._started = True

    async def ensure_page(self) -> Page:
        if not self._started:
            await self.start()
        if self.context is None:
            raise RuntimeError("browser context is unavailable")
        try:
            if self.page and not self.page.is_closed():
                return self.page
            self.page = self.context.pages[0] if self.context.pages else await self.context.new_page()
            return self.page
        except Exception:
            await self.close()
            await self.start()
            if self.page is None:
                raise RuntimeError("browser could not be restarted")
            return self.page

    async def close(self):
        async with self._lock:
            if self.context:
                await self.context.close()
                self.context = None
            if self.playwright:
                await self.playwright.stop()
                self.playwright = None
            self.page = None
            self._started = False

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
                    import shutil
                    shutil.rmtree(path)
                else:
                    path.unlink()
        await self.start()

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
