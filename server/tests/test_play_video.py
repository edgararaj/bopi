import asyncio

import pytest
from playwright.async_api import async_playwright

from app.engine.executor import FlowExecutor, OperationFailure
from app.models.flow import Operation


class FakeVideo:
    def __init__(self, visible: bool, width: int, height: int, has_source: bool):
        self.visible = visible
        self.bounds = {"width": width, "height": height}
        self.has_source = has_source

    async def is_visible(self):
        return self.visible

    async def bounding_box(self):
        return self.bounds

    async def evaluate(self, _script):
        return self.has_source


class FakeVideos:
    def __init__(self, videos):
        self.videos = videos

    async def count(self):
        return len(self.videos)

    def nth(self, index):
        return self.videos[index]


class FakeFrame:
    def __init__(self, videos):
        self.videos = FakeVideos(videos)

    def locator(self, selector):
        assert selector == "video"
        return self.videos


class FakePage:
    def __init__(self, frames):
        self.frames = frames


def test_play_video_operation_is_supported():
    assert Operation(action="play_video").action == "play_video"


def test_find_video_selects_largest_visible_video():
    small_video = FakeVideo(visible=True, width=320, height=180, has_source=True)
    large_video = FakeVideo(visible=True, width=1280, height=720, has_source=False)
    hidden_video = FakeVideo(visible=False, width=1920, height=1080, has_source=True)
    executor = FlowExecutor(manager=None, log=lambda _message: None)

    selected = asyncio.run(
        executor._find_video(FakePage([FakeFrame([small_video, large_video, hidden_video])]))
    )

    assert selected is large_video


def test_find_video_fails_when_page_has_no_visible_video():
    executor = FlowExecutor(manager=None, log=lambda _message: None)
    page = FakePage([FakeFrame([FakeVideo(False, 1280, 720, True)])])

    with pytest.raises(OperationFailure, match="no visible HTML video"):
        asyncio.run(executor._find_video(page))


def test_play_video_enters_fullscreen_and_fills_the_viewport():
    async def run():
        playwright = await async_playwright().start()
        browser = await playwright.chromium.launch(headless=True)
        try:
            page = await browser.new_page(viewport={"width": 1280, "height": 720})
            await page.set_content(
                '<video style="width: 320px; height: 180px"></video>'
            )
            await page.evaluate("""() => {
              const video = document.querySelector('video');
              let paused = true;
              Object.defineProperty(video, 'paused', { get: () => paused });
              video.play = async () => { paused = false; };
            }""")

            executor = FlowExecutor(manager=None, log=lambda _message: None)
            await executor._play_video(page)

            state = await page.evaluate("""() => {
              const video = document.querySelector('video');
              const bounds = video.getBoundingClientRect();
              return {
                fullscreen: document.fullscreenElement === video,
                width: bounds.width,
                height: bounds.height,
                viewportWidth: window.innerWidth,
                viewportHeight: window.innerHeight
              };
            }""")
            assert state["fullscreen"] is True
            assert state["width"] == state["viewportWidth"]
            assert state["height"] == state["viewportHeight"]
        finally:
            await browser.close()
            await playwright.stop()

    asyncio.run(run())
