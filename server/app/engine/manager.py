import asyncio
import json
import uuid
from datetime import datetime, timezone
from pathlib import Path

from app.config import (
    LOG_DIRECTORY,
    TRACE_DIRECTORY,
    TRACE_ALL_EXECUTIONS,
    LOG_RETENTION_DAYS,
    TRACE_RETENTION_DAYS,
)
from app.flows.loader import load_flow, substitute_flow
from app.models.execution import ExecutionState, OperationStatus, utcnow
from app.browser.manager import BrowserManager
from app.engine.executor import FlowExecutor, OperationFailure
from app.engine.events import ExecutionEventEmitter


class ExecutionManager:
    def __init__(self):
        self.executions: dict[str, ExecutionState] = {}
        self.tasks: dict[str, asyncio.Task] = {}
        self.cancel_events: dict[str, asyncio.Event] = {}
        self.event_emitters: dict[str, ExecutionEventEmitter] = {}
        self.browser = BrowserManager()
        self._replacement_lock = asyncio.Lock()
        # Execution currently driving the browser, and the context whose tracing
        # we started for it. Both are reset when the run finishes.
        self._active_id: str | None = None
        self._traced_context = None
        # Runs for every freshly launched browser context (first start and every
        # restart), so handlers and tracing survive browser recovery.
        self.browser.on_context_created = self._on_context_created
        LOG_DIRECTORY.mkdir(parents=True, exist_ok=True)
        TRACE_DIRECTORY.mkdir(parents=True, exist_ok=True)

    def log_path(self, execution_id: str) -> Path:
        return LOG_DIRECTORY / f"{execution_id}.jsonl"

    def log(self, execution_id: str, message: str) -> None:
        entry = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "execution_id": execution_id,
            "message": message,
        }
        with self.log_path(execution_id).open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(entry) + "\n")

    def submit(
        self,
        flow_name: str,
        parameters: dict[str, str],
        event_queue: asyncio.Queue | None = None,
    ) -> ExecutionState:
        if any(task and not task.done() for task in self.tasks.values()):
            raise RuntimeError("a flow execution is already controlling the browser")
        flow = load_flow(flow_name)
        resolved = substitute_flow(flow, parameters)
        execution_id = uuid.uuid4().hex[:12]
        state = ExecutionState(
            id=execution_id,
            flow_name=flow_name,
            parameters=parameters,
            status="accepted",
            created_at=utcnow(),
            operation_statuses=[
                OperationStatus(index=index, action=operation.action, status="pending")
                for index, operation in enumerate(resolved.operations)
            ],
        )
        self.executions[execution_id] = state
        self.cancel_events[execution_id] = asyncio.Event()
        emitter = ExecutionEventEmitter(execution_id, event_queue)
        self.event_emitters[execution_id] = emitter
        self.log(execution_id, f"accepted flow={flow_name} parameters={parameters}")
        task = asyncio.create_task(self._run(execution_id, resolved, emitter))
        self.tasks[execution_id] = task
        return state

    async def submit_replacing(
        self,
        flow_name: str,
        parameters: dict[str, str],
        event_queue: asyncio.Queue | None = None,
    ) -> ExecutionState:
        async with self._replacement_lock:
            flow = load_flow(flow_name)
            substitute_flow(flow, parameters)
            active_tasks = [
                (execution_id, task)
                for execution_id, task in self.tasks.items()
                if task and not task.done()
            ]
            for execution_id, task in active_tasks:
                self.cancel_events[execution_id].set()
                task.cancel()
            if active_tasks:
                await asyncio.gather(
                    *(task for _, task in active_tasks),
                    return_exceptions=True,
                )
                for execution_id, _ in active_tasks:
                    await self._finish_unstarted_cancellation(execution_id)
            return self.submit(flow_name, parameters, event_queue)

    async def _on_context_created(self, context) -> None:
        await self._install_event_handlers(context)
        if self._active_id:
            await self._begin_tracing(context)

    async def _begin_tracing(self, context) -> None:
        if context is None or context is self._traced_context:
            return
        try:
            await context.tracing.start(screenshots=False, snapshots=True, sources=True)
            self._traced_context = context
        except Exception as exc:
            if self._active_id:
                self.log(self._active_id, f"tracing could not start: {exc}")

    async def _run(self, execution_id: str, flow, emitter: ExecutionEventEmitter) -> None:
        state = self.executions[execution_id]
        state.status = "running"
        state.started_at = utcnow()
        cancel_event = self.cancel_events[execution_id]
        tracing_enabled = TRACE_ALL_EXECUTIONS
        self._active_id = execution_id

        try:
            # Starts the browser if needed, restarts it if it was closed or is
            # unresponsive. Handlers and tracing are attached by the context hook.
            await self.browser.ensure_healthy()
            await self._begin_tracing(self.browser.context)
            executor = FlowExecutor(
                self.browser,
                lambda message: self.log(execution_id, message),
                event_emitter=emitter,
            )
            await executor.execute(flow, state, cancel_event)
            state.status = "cancelled" if cancel_event.is_set() else "completed"
            state.finished_at = utcnow()
            self.log(execution_id, f"execution finished: {state.status}")
        except asyncio.CancelledError:
            state.status = "cancelled"
            state.finished_at = utcnow()
            state.failure_reason = "cancelled by user"
            self.log(execution_id, "execution cancelled")
        except Exception as exc:
            state.status = "failed"
            state.finished_at = utcnow()
            state.failure_reason = str(exc)
            if 0 <= state.current_operation_index < len(state.operation_statuses):
                state.operation_statuses[state.current_operation_index].status = "failed"
                state.operation_statuses[state.current_operation_index].error = str(exc)
            tracing_enabled = True
            self.log(execution_id, f"execution failed: {exc}")
        finally:
            state.recovery_attempts = getattr(locals().get("executor"), "recovery_attempts", 0)
            try:
                await self._update_page_state(state)
                context = self.browser.context
                if context is not None and context is self._traced_context:
                    if tracing_enabled:
                        trace_path = TRACE_DIRECTORY / f"{execution_id}.zip"
                        await context.tracing.stop(path=str(trace_path))
                    else:
                        await context.tracing.stop()
            except Exception as exc:
                self.log(execution_id, f"execution finalization failed: {exc}")
                if state.status == "running":
                    state.status = "failed"
                    state.failure_reason = str(exc)
            self._traced_context = None
            self._active_id = None
            if state.finished_at is None:
                state.finished_at = utcnow()
            await emitter.emit_termination(state.status, state.failure_reason)

    async def _install_event_handlers(self, context) -> None:
        if not context:
            return

        def page_handler(page):
            self.browser.page = page
            page.set_default_timeout(15000)
            page.set_default_navigation_timeout(30000)

            async def dialog_handler(dialog):
                if dialog.type == "alert":
                    await dialog.accept()
                else:
                    await dialog.dismiss()

            page.on("dialog", lambda dialog: asyncio.create_task(dialog_handler(dialog)))
            page.on("popup", lambda popup: asyncio.create_task(self._popup_handler(popup)))

        context.on("page", lambda page: page_handler(page))
        for page in context.pages:
            page_handler(page)

    async def _popup_handler(self, popup) -> None:
        if popup.url and popup.url.startswith(("http://", "https://")):
            await popup.wait_for_load_state("domcontentloaded")
            self.browser.page = popup

    async def _update_page_state(self, state: ExecutionState) -> None:
        page = self.browser.page
        if page:
            try:
                state.browser_url = page.url
                state.page_title = await page.title()
            except Exception:
                pass

    async def cancel(self, execution_id: str) -> bool:
        task = self.tasks.get(execution_id)
        event = self.cancel_events.get(execution_id)
        if not task or task.done() or not event:
            return False
        event.set()
        task.cancel()
        await asyncio.gather(task, return_exceptions=True)
        await self._finish_unstarted_cancellation(execution_id)
        return True

    async def _finish_unstarted_cancellation(self, execution_id: str) -> None:
        state = self.executions[execution_id]
        if state.finished_at is not None:
            return
        state.status = "cancelled"
        state.finished_at = utcnow()
        state.failure_reason = "cancelled by user"
        self.log(execution_id, "execution cancelled before it started")
        await self.event_emitters[execution_id].emit_termination(
            state.status,
            state.failure_reason,
        )

    def detach_event_emitter(self, execution_id: str) -> None:
        emitter = self.event_emitters.get(execution_id)
        if emitter:
            emitter.detach()

    async def shutdown(self) -> None:
        for task in self.tasks.values():
            if not task.done():
                task.cancel()
        if self.tasks:
            await asyncio.gather(*self.tasks.values(), return_exceptions=True)
        await self.browser.close()

    def cleanup(self) -> None:
        import time
        for directory, retention in (
            (LOG_DIRECTORY, LOG_RETENTION_DAYS),
            (TRACE_DIRECTORY, TRACE_RETENTION_DAYS),
        ):
            if not directory.exists():
                continue
            cutoff = time.time() - retention * 86400
            for path in directory.iterdir():
                if path.is_file() and path.stat().st_mtime < cutoff:
                    path.unlink()