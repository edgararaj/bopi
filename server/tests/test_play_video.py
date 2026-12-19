import asyncio

import pytest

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
