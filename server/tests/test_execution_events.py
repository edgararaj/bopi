import asyncio
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock

from app.engine import manager as manager_module
from app.engine.events import ExecutionEventEmitter
from app.engine.manager import ExecutionManager
from app.models.execution import ExecutionState, utcnow


class FakeExecutor:
    def __init__(self, _browser, _log, event_emitter=None):
        self.event_emitter = event_emitter
        self.recovery_attempts = 0

    async def execute(self, flow, _state, _cancel_event):
        for output in flow.outputs:
            await self.event_emitter.emit("action_output", **output)
        if flow.error:
            raise RuntimeError(flow.error)


def build_manager(tmp_path: Path, monkeypatch):
    monkeypatch.setattr(manager_module, "LOG_DIRECTORY", tmp_path / "logs")
    monkeypatch.setattr(manager_module, "TRACE_DIRECTORY", tmp_path / "traces")
    manager = ExecutionManager()
    tracing = SimpleNamespace(start=AsyncMock(), stop=AsyncMock())
    context = SimpleNamespace(tracing=tracing)
    manager.browser = SimpleNamespace(
        start=AsyncMock(),
        context=context,
        page=None,
    )
    manager._install_event_handlers = AsyncMock()
    return manager


def build_state(execution_id: str) -> ExecutionState:
    return ExecutionState(
        id=execution_id,
        flow_name="test",
        status="accepted",
        created_at=utcnow(),
    )


def test_execution_emits_termination_with_or_without_action_outputs(tmp_path, monkeypatch):
    monkeypatch.setattr(manager_module, "FlowExecutor", FakeExecutor)

    async def run():
        manager = build_manager(tmp_path, monkeypatch)
        queue = asyncio.Queue()
        emitter = ExecutionEventEmitter("no-output", queue)
        manager.executions["no-output"] = build_state("no-output")
        manager.cancel_events["no-output"] = asyncio.Event()
        await manager._run(
            "no-output",
            SimpleNamespace(outputs=[], error=None),
            emitter,
        )
        assert await queue.get() == {
            "type": "flow_terminated",
            "execution_id": "no-output",
            "status": "completed",
        }

        queue = asyncio.Queue()
        emitter = ExecutionEventEmitter("one-output", queue)
        manager.executions["one-output"] = build_state("one-output")
        manager.cancel_events["one-output"] = asyncio.Event()
        await manager._run(
            "one-output",
            SimpleNamespace(
                outputs=[{
                    "action": "collect_stream_links",
                    "output": "stream_links",
                    "data": {
                        "channels": [],
                        "link": "https://a.test/match",
                        "links": [],
                        "count": 0,
                        "play_flow": "play_dzeko11",
                    },
                }],
                error=None,
            ),
            emitter,
        )
        one_output_events = [queue.get_nowait(), queue.get_nowait()]
        assert [event["type"] for event in one_output_events] == [
            "action_output", "flow_terminated"
        ]

        queue = asyncio.Queue()
        emitter = ExecutionEventEmitter("multi-output", queue)
        manager.executions["multi-output"] = build_state("multi-output")
        manager.cancel_events["multi-output"] = asyncio.Event()
        outputs = [
            {
                "action": "collect_stream_links",
                "output": "stream_links",
                "data": {
                    "channels": ["Canal 1"],
                    "link": "https://a.test/match",
                    "links": [{"name": "Canal 1", "url": "https://a.test/video"}],
                    "count": 1,
                    "play_flow": "play_dzeko11",
                },
            },
            {
                "action": "collect_stream_links",
                "output": "stream_links",
                "data": {
                    "channels": [],
                    "link": "https://a.test/match",
                    "links": [],
                    "count": 0,
                    "play_flow": "play_pirlotv",
                },
            },
        ]
        await manager._run(
            "multi-output",
            SimpleNamespace(outputs=outputs, error=None),
            emitter,
        )
        events = [queue.get_nowait(), queue.get_nowait(), queue.get_nowait()]
        assert [event["type"] for event in events] == [
            "action_output", "action_output", "flow_terminated"
        ]
        assert events[0]["data"]["count"] == 1
        assert events[1]["data"] == {
            "channels": [],
            "link": "https://a.test/match",
            "links": [],
            "count": 0,
            "play_flow": "play_pirlotv",
        }
        assert events[2]["status"] == "completed"

    asyncio.run(run())


def test_failed_flow_emits_failure_termination(tmp_path, monkeypatch):
    monkeypatch.setattr(manager_module, "FlowExecutor", FakeExecutor)

    async def run():
        manager = build_manager(tmp_path, monkeypatch)
        queue = asyncio.Queue()
        manager.executions["failed"] = build_state("failed")
        manager.cancel_events["failed"] = asyncio.Event()

        await manager._run(
            "failed",
            SimpleNamespace(outputs=[], error="operation broke"),
            ExecutionEventEmitter("failed", queue),
        )

        assert await queue.get() == {
            "type": "flow_terminated",
            "execution_id": "failed",
            "status": "failed",
            "error": "operation broke",
        }

    asyncio.run(run())


def test_detached_client_does_not_block_or_cancel_execution(tmp_path, monkeypatch):
    monkeypatch.setattr(manager_module, "FlowExecutor", FakeExecutor)

    async def run():
        manager = build_manager(tmp_path, monkeypatch)
        queue = asyncio.Queue()
        emitter = ExecutionEventEmitter("disconnected", queue)
        manager.executions["disconnected"] = build_state("disconnected")
        manager.cancel_events["disconnected"] = asyncio.Event()
        manager.event_emitters["disconnected"] = emitter
        manager.detach_event_emitter("disconnected")

        await manager._run(
            "disconnected",
            SimpleNamespace(outputs=[{"action": "sample", "output": "x", "data": 1}], error=None),
            emitter,
        )

        assert manager.executions["disconnected"].status == "completed"
        assert manager.cancel_events["disconnected"].is_set() is False
        assert queue.empty()

    asyncio.run(run())
