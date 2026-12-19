import asyncio
from pathlib import Path

from playwright.async_api import async_playwright

from app.engine.events import ExecutionEventEmitter
from app.engine.executor import FlowExecutor
from app.models.flow import Operation
from app.stream_detection.streaming_link_detector import StreamingLinkDetector


FIXTURES = Path(__file__).parent / "fixtures" / "stream_links"
BASE_URL = "https://event.example/match/"


def test_stream_link_detector_fixtures():
    async def run():
        playwright = await async_playwright().start()
        browser = await playwright.chromium.launch(headless=True)
        try:
            page = await browser.new_page()
            detector = StreamingLinkDetector()
            expected = {
                "canal_list.html": [
                    ("Canal 1", "https://event.example/channel1"),
                    ("Canal 2 (HD)", "https://event.example/channel2"),
                    ("Canal 3 HD", "https://event.example/channel3"),
                ],
                "sport_tv_card.html": [
                    ("Sport TV2 PT", "https://streams.example/1"),
                    ("Sport TV+ PT", "https://streams.example/2"),
                ],
                "separate_containers.html": [
                    ("DAZN", "https://streams.example/dazn"),
                    ("ESPN", "https://streams.example/espn"),
                ],
                "unrelated_navigation.html": [],
                "hidden_nested_duplicates.html": [
                    ("Canal 6 (HD)", "https://event.example/canal-six"),
                ],
                "channel_buttons.html": [
                    ("SPORT TV 2 PT", "https://event.example/sport-tv"),
                    ("beIN Sports", "https://event.example/bein"),
                ],
                "no_stream_links.html": [],
            }

            for filename, expected_links in expected.items():
                html = (FIXTURES / filename).read_text(encoding="utf-8")
                await page.set_content(
                    f'<base href="{BASE_URL}">{html}',
                    wait_until="domcontentloaded",
                )
                url_before = page.url
                result = await detector.detect(page)
                assert [(link["name"], link["url"]) for link in result["links"]] == expected_links, filename
                assert result["count"] == len(expected_links), filename
                assert page.url == url_before, filename
                if filename == "canal_list.html":
                    assert await page.evaluate("() => window.clicked || false") is False
        finally:
            await browser.close()
            await playwright.stop()

    asyncio.run(run())


def test_stream_link_detector_debug_overlay_is_non_interactive():
    async def run():
        playwright = await async_playwright().start()
        browser = await playwright.chromium.launch(headless=True)
        try:
            page = await browser.new_page()
            html = (FIXTURES / "canal_list.html").read_text(encoding="utf-8")
            await page.set_content(f'<base href="{BASE_URL}">{html}')

            result = await StreamingLinkDetector().detect(page, debug=True)

            assert result["count"] == 3
            assert len(result["debug"]) == 3
            assert await page.locator("#stream-link-detector-debug > div").count() == 3
            assert await page.locator("#stream-link-detector-debug").evaluate(
                "(element) => getComputedStyle(element).pointerEvents"
            ) == "none"
            assert any(item["container"] for item in result["debug"])
            assert await page.evaluate("() => window.clicked || false") is False
        finally:
            await browser.close()
            await playwright.stop()

    asyncio.run(run())


def test_collect_stream_links_action_stores_result_in_flow_outputs(monkeypatch):
    from app.engine import executor as executor_module

    results = [
        {"links": [{"name": "Canal 1", "url": "https://example.test/1"}], "count": 1},
        {"links": [], "count": 0},
    ]

    class FakeDetector:
        async def detect(self, page, *, debug=False):
            assert page == "current page"
            assert debug is True
            return results.pop(0)

    class FakeManager:
        async def ensure_page(self):
            return "current page"

    monkeypatch.setattr(executor_module, "StreamingLinkDetector", FakeDetector)
    event_queue = asyncio.Queue()
    executor = FlowExecutor(
        FakeManager(),
        log=lambda _message: None,
        event_emitter=ExecutionEventEmitter("execution-1", event_queue),
    )
    operation = Operation(action="collect_stream_links", output="stream_links", debug=True)

    async def execute_twice():
        await executor._execute_operation(operation)
        await executor._execute_operation(operation)
        return [event_queue.get_nowait(), event_queue.get_nowait()]

    events = asyncio.run(execute_twice())
    assert events == [
        {
            "type": "action_output",
            "execution_id": "execution-1",
            "action": "collect_stream_links",
            "output": "stream_links",
            "data": {"links": [{"name": "Canal 1", "url": "https://example.test/1"}], "count": 1},
        },
        {
            "type": "action_output",
            "execution_id": "execution-1",
            "action": "collect_stream_links",
            "output": "stream_links",
            "data": {"links": [], "count": 0},
        },
    ]
    assert executor.outputs["stream_links"] == {"links": [], "count": 0}


def test_collect_stream_links_action_has_only_output_and_debug_options():
    operation = Operation(action="collect_stream_links", output="stream_links")
    assert operation.output == "stream_links"
    assert operation.debug is False
