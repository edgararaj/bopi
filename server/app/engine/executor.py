import asyncio
import json
import re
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
from app.operations.registry import LocatorNotFound, resolve_locator
from app.stream_detection.streaming_link_detector import StreamingLinkDetector
from app.engine.events import ExecutionEventEmitter


class OperationFailure(Exception):
    pass


class FlowExecutor:
    def __init__(
        self,
        manager: BrowserManager,
        log: Callable[[str], None],
        event_emitter: ExecutionEventEmitter | None = None,
    ):
        self.manager = manager
        self.log = log
        self.event_emitter = event_emitter
        self.recovery_attempts = 0
        self.outputs: dict[str, object] = {}

    async def execute(self, flow: Flow, state, cancel_event: asyncio.Event) -> None:
        start = time.monotonic()
        total_attempts = 0
        self.outputs = state.outputs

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
                    # If the browser gets restarted during this attempt, the page
                    # state is gone and earlier steps have to be replayed.
                    generation = self.manager.generation
                    try:
                        runtime_operation = self._resolve_runtime_operation(operation)
                        await self._execute_operation(runtime_operation)
                        await self._verify_operation(runtime_operation)
                        await self.manager.ensure_kiosk_mode()
                    except asyncio.CancelledError:
                        raise
                    except LocatorNotFound as exc:
                        status.error = str(exc)
                        self.log(f"operation {index}: failed: {exc}")
                        raise OperationFailure(str(exc)) from exc
                    except (PlaywrightError, PlaywrightTimeoutError, OperationFailure, RuntimeError) as exc:
                        status.error = str(exc)
                        self.log(f"operation {index}: attempt {retry + 1} failed: {exc}")
                        if retry >= MAX_OPERATION_RETRIES:
                            if self._is_closed_browser_error(exc):
                                await self._recover(operation, exc)
                            raise OperationFailure(str(exc))
                        self.recovery_attempts += 1
                        await self._recover(operation, exc)
                        if self.manager.generation != generation:
                            await self._replay(flow.operations, index)
                    except Exception:
                        raise
                    else:
                        status.status = "completed"
                        state.completed_operations.append(index)
                        self.log(f"operation {index}: completed")
                        break
                else:
                    raise OperationFailure("operation exhausted retries")
            except asyncio.CancelledError:
                status.status = "skipped"
                raise

    async def _execute_operation(self, operation: Operation) -> None:
        page = await self.manager.ensure_page()

        if operation.action == "collect_stream_links":
            result = await StreamingLinkDetector().detect(
                page,
                play_flow=operation.play_flow,
                debug=operation.debug,
            )
            if operation.output:
                self.outputs[operation.output] = result
            await self.emit_action_output(
                action=operation.action,
                output=operation.output,
                data=result,
            )
            self.log(f"collect_stream_links: found {result['count']} links")
            self.log(f"collect_stream_links: {result}")
            return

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

        if operation.action == "play_video":
            await self._play_video(page)
            return

        raise OperationFailure(f"unsupported action: {operation.action}")

    async def emit_action_output(
        self,
        *,
        action: str,
        output: str | None,
        data: object,
    ) -> None:
        if self.event_emitter:
            await self.event_emitter.emit(
                "action_output",
                action=action,
                output=output,
                data=data,
            )

    def _resolve_runtime_operation(self, operation: Operation) -> Operation:
        raw = operation.model_dump()
        pattern = re.compile(
            r"\{\{\s*([A-Za-z_][A-Za-z0-9_]*)\s*\}\}|(?<!\{)\{([A-Za-z_][A-Za-z0-9_]*)\}(?!\})"
        )

        def substitute(value):
            if not isinstance(value, str):
                return value

            def replace(match):
                key = match.group(1) or match.group(2)
                if key not in self.outputs:
                    return match.group(0)
                return json.dumps(self.outputs[key], ensure_ascii=False)

            return pattern.sub(replace, value)

        return Operation.model_validate({
            key: substitute(value) if isinstance(value, str) else value
            for key, value in raw.items()
        })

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
        elif operation.action == "play_video":
            playing = False
            for frame in page.frames:
                playing = await frame.evaluate(
                    """() => Array.from(document.querySelectorAll('video')).some(video =>
                      !video.paused &&
                      !video.muted &&
                      video.volume > 0 &&
                      (document.fullscreenElement === video || video.webkitDisplayingFullscreen)
                    )"""
                )
                if playing:
                    break
            if not playing:
                raise OperationFailure(
                    "video playback is not active, unmuted, and fullscreen"
                )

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

    async def _play_video(self, page) -> None:
        video = await self._find_video(page)
        await video.scroll_into_view_if_needed()
        try:
            await video.click(timeout=2000)
        except PlaywrightTimeoutError:
            self.log("play_video: video click was blocked; trying the media API")

        try:
            state = await video.evaluate(
                """async video => {
                  video.muted = false;
                  video.volume = Math.max(video.volume, 0.5);
                  if (document.fullscreenElement !== video) {
                    await video.requestFullscreen({ navigationUI: 'hide' });
                  }
                  if (video.paused) await video.play();
                  return {
                    playing: !video.paused,
                    unmuted: !video.muted && video.volume > 0,
                    fullscreen: document.fullscreenElement === video ||
                      video.webkitDisplayingFullscreen,
                  };
                }"""
            )
        except PlaywrightError as exc:
            raise OperationFailure(f"video playback failed: {exc}") from exc

        if not all(state.values()):
            raise OperationFailure(
                "video could not be started unmuted and fullscreen"
            )
        self.log("play_video: playing visible video fullscreen with audio")

    async def _find_video(self, page):
        selected = None
        selected_score = (-1, False)

        for frame in page.frames:
            videos = frame.locator("video")
            for index in range(await videos.count()):
                video = videos.nth(index)
                if not await video.is_visible():
                    continue
                bounds = await video.bounding_box()
                if bounds is None:
                    continue
                has_source = await video.evaluate(
                    """video => Boolean(
                      video.currentSrc ||
                      video.src ||
                      video.querySelector('source[src]')
                    )"""
                )
                score = (bounds["width"] * bounds["height"], has_source)
                if score > selected_score:
                    selected = video
                    selected_score = score

        if selected is None:
            raise OperationFailure("no visible HTML video element was found")
        return selected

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

    async def _recover(self, operation: Operation, error: Exception | None = None) -> None:
        """Bring the browser back to a usable state. Never raises (except for
        cancellation) so a failed recovery just leads to the next retry."""
        try:
            # Restarts the browser if it is dead, or switches to another open
            # tab / opens a new one if only the page was closed.
            page = await self.manager.ensure_healthy()
            if error is not None and self._is_closed_browser_error(error):
                self.log(f"recovery: browser or page was closed; restored it for {operation.action}")
            else:
                await self.manager.wait_for_ready(page)
                await page.bring_to_front()
                self.log(f"recovery: reconstructed page state for {operation.action}")
            await self.manager.ensure_kiosk_mode()
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            self.log(f"recovery: failed: {exc}")

    async def _replay(self, operations: list[Operation], index: int) -> None:
        """After a browser restart the page is blank. Re-run the steps since the
        last `open` so the failed operation has the state it expects."""
        if operations[index].action == "open":
            return
        start = next(
            (i for i in range(index - 1, -1, -1) if operations[i].action == "open"),
            None,
        )
        if start is None:
            return
        self.log(f"recovery: replaying operations {start}..{index - 1}")
        for i in range(start, index):
            replay_op = self._resolve_runtime_operation(operations[i])
            if replay_op.action == "collect_stream_links":
                continue
            try:
                await self._execute_operation(replay_op)
                await self._verify_operation(replay_op)
            except (PlaywrightError, PlaywrightTimeoutError, OperationFailure, RuntimeError) as exc:
                self.log(f"recovery: replay of operation {i} failed: {exc}")
                return

    @staticmethod
    def _is_closed_browser_error(error: Exception) -> bool:
        message = str(error).casefold()
        return any(
            phrase in message
            for phrase in (
                "target page, context or browser has been closed",
                "target closed",
                "page has been closed",
                "context has been closed",
                "browser has been closed",
                "browser has been disconnected",
                "has been closed",
                "connection closed",
            )
        )