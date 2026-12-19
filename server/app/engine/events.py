import asyncio


class ExecutionEventEmitter:
    def __init__(self, execution_id: str, queue: asyncio.Queue | None = None):
        self.execution_id = execution_id
        self._queue = queue

    async def emit(self, event_type: str, **payload) -> None:
        if self._queue is None:
            return
        self._queue.put_nowait({
            "type": event_type,
            "execution_id": self.execution_id,
            **payload,
        })

    async def emit_termination(self, status: str, error: str | None = None) -> None:
        event = {"status": status}
        if error:
            event["error"] = error
        await self.emit("flow_terminated", **event)

    def detach(self) -> None:
        self._queue = None
