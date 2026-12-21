import asyncio
from unittest.mock import AsyncMock, Mock

import pytest
from playwright.async_api import Error as PlaywrightError

from app.engine.executor import FlowExecutor, OperationFailure
from app.models.execution import ExecutionState, OperationStatus, utcnow
from app.models.flow import Flow, Operation
from app.operations.registry import LocatorNotFound


def test_execute_restores_kiosk_after_each_operation_attempt():
    operations = [
        Operation(action="open", url="https://example.test/first"),
        Operation(action="open", url="https://example.test/second"),
    ]
    state = ExecutionState(
        id="execution-1",
        flow_name="kiosk_test",
        status="running",
        created_at=utcnow(),
        operation_statuses=[
            OperationStatus(index=index, action=operation.action, status="pending")
            for index, operation in enumerate(operations)
        ],
    )
    manager = Mock(ensure_kiosk_mode=AsyncMock())
    executor = FlowExecutor(manager, log=lambda _message: None)
    executor._execute_operation = AsyncMock(
        side_effect=[RuntimeError("temporary failure"), None, None]
    )
    executor._verify_operation = AsyncMock()
    executor._recover = AsyncMock()

    asyncio.run(
        executor.execute(
            Flow(name="kiosk_test", operations=operations),
            state,
            asyncio.Event(),
        )
    )

    assert manager.ensure_kiosk_mode.await_count == 3
    assert executor._execute_operation.await_count == 3
    assert [status.status for status in state.operation_statuses] == [
        "completed",
        "completed",
    ]


def test_execute_reinitializes_browser_when_target_is_closed():
    operation = Operation(action="open", url="https://example.test")
    state = ExecutionState(
        id="execution-closed",
        flow_name="closed_target",
        status="running",
        created_at=utcnow(),
        operation_statuses=[
            OperationStatus(index=0, action=operation.action, status="pending")
        ],
    )
    manager = Mock(
        ensure_kiosk_mode=AsyncMock(),
        reinitialize=AsyncMock(),
    )
    executor = FlowExecutor(manager, log=lambda _message: None)
    executor._execute_operation = AsyncMock(
        side_effect=[
            PlaywrightError("Target page, context or browser has been closed"),
            None,
        ]
    )
    executor._verify_operation = AsyncMock()

    asyncio.run(
        executor.execute(
            Flow(name="closed_target", operations=[operation]),
            state,
            asyncio.Event(),
        )
    )

    manager.reinitialize.assert_awaited_once_with()
    assert executor._execute_operation.await_count == 2
    assert state.operation_statuses[0].status == "completed"


def test_missing_find_target_fails_without_retrying():
    operation = Operation(action="find", text="Missing")
    state = ExecutionState(
        id="execution-find-missing",
        flow_name="find_missing",
        status="running",
        created_at=utcnow(),
        operation_statuses=[
            OperationStatus(index=0, action=operation.action, status="pending")
        ],
    )
    manager = Mock(generation=0, ensure_kiosk_mode=AsyncMock())
    executor = FlowExecutor(manager, log=lambda _message: None)
    executor._execute_operation = AsyncMock(
        side_effect=LocatorNotFound("find target 'Missing' was not found")
    )

    with pytest.raises(OperationFailure, match="find target 'Missing' was not found"):
        asyncio.run(
            executor.execute(
                Flow(name="find_missing", operations=[operation]),
                state,
                asyncio.Event(),
            )
        )

    executor._execute_operation.assert_awaited_once()
    assert state.operation_statuses[0].attempts == 1
