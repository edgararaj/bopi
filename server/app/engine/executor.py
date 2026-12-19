import asyncio
import time
from pathlib import Path
from typing import Callable
from playwright.async_api import Error as PlaywrightError, TimeoutError as PlaywrightTimeoutError

from app.config import (
    MAX_EXECUTION_SECONDS,
    MAX_OPERATION_ATTEMPTS,
    MAX_OPERATION_RETRIES,
)
from app.models.flow import Flow, Operation
from app.browser.manager import BrowserManager
from app.operations.registry import resolve_locator


class OperationFailure(Exception):
    pass


class FlowExecutor:
    def __init__(self, manager: BrowserManager, log: Callable[[str], None]):
        self.manager = manager
        self.log = log
        self.recovery_attempts = 0

    async def execute(self, flow: Flow, state, cancel_event: asyncio.Event) -> None:
        start = time.monotonic()
        total_attempts = 0

        for index, operation in enumerate(flow.operations):
            state.current_operation_index = index
            status = state.operation_statuses[index]
            status.status = "running"
            self.log(f"operation {index}: starting {operation.action}")

            try:
                for retry in range(MAX_OPERATION_RETRIES + 1):
                    if cancel_event.is_set():
                        status.status = "cancelled" if hasattr(status, "cancelled") else "skipped"
                        raise asyncio.CancelledError()
                    if time.monotonic() - start > MAX_EXECUTION_SECONDS:
                        raise OperationFailure("maximum execution duration reached")
                    if total_attempts >= MAX_OPERATION_ATTEMPTS:
                        raise OperationFailure("maximum operation attempts reached")

                    total_attempts += 1
                    status.attempts += 1
                    try:
                        await self._execute_operation(operation)
                        await self._verify_operation(operation)
                        status.status = "completed"
                        state.completed_operations.append(index)
                        self.log(f"operation {index}: completed")
                        break
                    except asyncio.CancelledError:
                        raise
                    except (PlaywrightError, PlaywrightTimeoutError, OperationFailure, RuntimeError) as exc:
                        status.error = str(exc)
                        self.log(f"operation {index}: attempt {retry + 1} failed: {exc}")
                        if retry >= MAX_OPERATION_RETRIES:
                            raise OperationFailure(str(exc))
                        self.recovery_attempts += 1
                        await self._recover(operation)
                else:
                    raise OperationFailure("operation exhausted retries")
            except asyncio.CancelledError:
                status.status = "skipped"
                raise

    async def _execute_operation(self, operation: Operation) -> None:
        page = await self.manager.ensure_page()

        if operation.action == "open":
            url = self.manager.validate_url(operation.url or "")
            await page.goto(url, wait_until="domcontentloaded")
            await self.manager.wait_for_ready(page)
            title = await page.title()
            self.log(f"navigation opened {page.url} ({title})")
            return

        if operation.action in {"back", "forward", "reload"}:
            if operation.action == "back":
                await page.go_back(wait_until="domcontentloaded")
            elif operation.action == "forward":
                await page.go_forward(wait_until="domcontentloaded")
            else:
                await page.reload(wait_until="domcontentloaded")
            await self.manager.wait_for_ready(page)
            return

        if operation.action == "find":
            locator = await resolve_locator(page, operation)
            await locator.scroll_into_view_if_needed()
            if operation.click:
                await self._click_with_navigation(locator)
            return

        if operation.action in {"click", "type", "fill", "select", "scroll"}:
            locator = await resolve_locator(page, operation)
            await locator.scroll_into_view_if_needed()
            if operation.action == "click":
                await self._click_with_navigation(locator)
            elif operation.action == "type":
                await locator.type(operation.value or "")
            elif operation.action == "fill":
                await locator.fill(operation.value or "")
            elif operation.action == "select":
                await locator.select_option(label=operation.value)
            elif operation.action == "scroll":
                if operation.direction in {"top", "bottom"}:
                    await page.evaluate(
                        """direction => window.scrollTo(0, direction === 'top' ? 0 : document.documentElement.scrollHeight)""",
                        operation.direction,
                    )
                elif operation.amount is not None:
                    await page.evaluate(
                        """amount => window.scrollBy(0, amount)""",
                        operation.amount,
                    )
                else:
                    await locator.scroll_into_view_if_needed()
            return

        if operation.action == "press":
            page = await self.manager.ensure_page()
            await page.keyboard.press(operation.key or "")
            return

        if operation.action in {"unmute", "mute"}:
            await self._set_media_muted(operation.action == "mute")
            return

        if operation.action == "fullscreen":
            await self._enter_fullscreen(page)
            return

        raise OperationFailure(f"unsupported action: {operation.action}")

    async def _click_with_navigation(self, locator) -> None:
        page = await self.manager.ensure_page()
        try:
            async with page.expect_navigation(timeout=3000, wait_until="domcontentloaded"):
                await locator.click()
        except PlaywrightTimeoutError:
            pass
        await self.manager.wait_for_ready(page)

    async def _verify_operation(self, operation: Operation) -> None:
        page = await self.manager.ensure_page()
        if operation.action == "open":
            await self.manager.wait_for_ready(page)
            if not page.url or page.url.startswith("about:"):
                raise OperationFailure("open did not result in a usable page")
        elif operation.action in {"find", "click", "type", "fill", "select", "scroll"}:
            await page.wait_for_load_state("domcontentloaded")
        elif operation.action in {"unmute", "mute"}:
            desired = operation.action == "mute"
            muted = await page.evaluate(
                """() => {
                  const media = Array.from(document.querySelectorAll('video,audio'));
                  return media.length === 0 ? null : media.every(element => element.muted);
                }"""
            )
            if muted is not None and muted != desired:
                raise OperationFailure("media mute state could not be verified")
        elif operation.action == "fullscreen":
            active = await page.evaluate("() => Boolean(document.fullscreenElement)")
            if not active:
                raise OperationFailure("fullscreen state could not be verified")

    async def _set_media_muted(self, muted: bool) -> None:
        page = await self.manager.ensure_page()
        media = page.locator("video, audio")
        count = await media.count()
        if count:
            changed = await page.evaluate(
                """muted => {
                  const media = Array.from(document.querySelectorAll('video,audio'));
                  for (const element of media) {
                    element.muted = muted;
                    element.volume = muted ? element.volume : Math.max(element.volume, 0.5);
                  }
                  return media.every(element => element.muted === muted);
                }""",
                muted,
            )
            if changed:
                return

        candidates = [
            page.get_by_role("button", name="Mute" if not muted else "Unmute"),
            page.get_by_label("Mute" if not muted else "Unmute"),
        ]
        for candidate in candidates:
            if await candidate.count():
                await candidate.first.click()
                return
        raise OperationFailure("no native or accessible media mute control was found")

    async def _enter_fullscreen(self, page) -> None:
        fullscreen = await page.evaluate("() => Boolean(document.fullscreenElement)")
        if fullscreen:
            return

        controls = [
            page.get_by_role("button", name="Fullscreen"),
            page.get_by_role("button", name="Full screen"),
            page.get_by_label("Fullscreen"),
            page.locator("video"),
        ]
        for locator in controls:
            try:
                if await locator.count():
                    await locator.first.click()
                    break
            except PlaywrightError:
                continue
        else:
            await page.evaluate(
                """async () => {
                  const media = document.querySelector('video');
                  if (!media) throw new Error('no media element found');
                  await media.requestFullscreen();
                }"""
            )

    async def _recover(self, operation: Operation) -> None:
        page = await self.manager.ensure_page()
        try:
            await self.manager.wait_for_ready(page)
            await page.bring_to_front()
            self.log(f"recovery: reconstructed page state for {operation.action}")
        except Exception as exc:
            self.log(f"recovery: page state inspection failed: {exc}")
