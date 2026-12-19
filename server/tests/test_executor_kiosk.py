import asyncio
from unittest.mock import AsyncMock, Mock

from app.engine.executor import FlowExecutor
from app.models.execution import ExecutionState, OperationStatus, utcnow
from app.models.flow import Flow, Operation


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
