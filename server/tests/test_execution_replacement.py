import asyncio
from unittest.mock import Mock

import pytest

from app.engine import manager as manager_module
from app.engine.events import ExecutionEventEmitter
from app.engine.manager import ExecutionManager
from app.models.execution import ExecutionState, utcnow


def test_submit_replacing_cancels_active_execution_before_submitting(monkeypatch):
    async def run():
        manager = object.__new__(ExecutionManager)
        manager.tasks = {}
        manager.cancel_events = {"old": asyncio.Event()}
        manager._replacement_lock = asyncio.Lock()
        manager.executions = {
            "old": ExecutionState(
                id="old",
                flow_name="collect",
                status="accepted",
                created_at=utcnow(),
            )
        }
        manager.event_emitters = {"old": ExecutionEventEmitter("old")}
        manager.log = Mock()
        old_task = asyncio.create_task(asyncio.sleep(60))
        manager.tasks["old"] = old_task
        monkeypatch.setattr(manager_module, "load_flow", Mock(return_value=object()))
        monkeypatch.setattr(manager_module, "substitute_flow", Mock())
        submitted = Mock(return_value="new-execution")

        def submit(flow_name, parameters, event_queue):
            assert old_task.done()
            return submitted(flow_name, parameters, event_queue)

        manager.submit = submit
        result = await manager.submit_replacing("play", {"team_name": "Porto"})

        assert manager.cancel_events["old"].is_set()
        assert old_task.cancelled()
        assert result == "new-execution"
        submitted.assert_called_once_with("play", {"team_name": "Porto"}, None)

    asyncio.run(run())


def test_invalid_replacement_does_not_cancel_current_execution(monkeypatch):
    async def run():
        manager = object.__new__(ExecutionManager)
        manager.tasks = {}
        manager.cancel_events = {"old": asyncio.Event()}
        manager._replacement_lock = asyncio.Lock()
        manager.executions = {
            "old": ExecutionState(
                id="old",
                flow_name="collect",
                status="accepted",
                created_at=utcnow(),
            )
        }
        manager.event_emitters = {"old": ExecutionEventEmitter("old")}
        manager.log = Mock()
        old_task = asyncio.create_task(asyncio.sleep(60))
        manager.tasks["old"] = old_task

        def fail_load(_flow_name):
            raise ValueError("invalid flow")

        monkeypatch.setattr(manager_module, "load_flow", fail_load)
        with pytest.raises(ValueError, match="invalid flow"):
            await manager.submit_replacing("missing", {})

        assert not manager.cancel_events["old"].is_set()
        assert not old_task.done()
        old_task.cancel()
        await asyncio.gather(old_task, return_exceptions=True)

    asyncio.run(run())
