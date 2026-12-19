import asyncio

from fastapi import APIRouter, Body, HTTPException, Response, WebSocket, WebSocketDisconnect

from app.engine.manager import ExecutionManager
from app.flows.loader import FlowLoadError, FlowParameterError, list_flows, load_flow
from app.config import API_AUTH_TOKEN, FRONTEND_ORIGINS, TRACE_DIRECTORY


router = APIRouter()
_manager: ExecutionManager | None = None


def attach_manager(manager: ExecutionManager) -> None:
    global _manager
    _manager = manager


def get_manager() -> ExecutionManager:
    if _manager is None:
        raise RuntimeError("execution manager is not initialized")
    return _manager


async def _send_websocket_json(websocket: WebSocket, payload: dict) -> bool:
    try:
        await websocket.send_json(payload)
        return True
    except (WebSocketDisconnect, RuntimeError):
        return False


async def _close_websocket(websocket: WebSocket, code: int = 1000) -> None:
    try:
        await websocket.close(code=code)
    except (WebSocketDisconnect, RuntimeError):
        pass


@router.get("/health")
async def health():
    return {"status": "ok"}


@router.get("/flows")
async def flows():
    return {"flows": list_flows()}


@router.get("/flows/{flow_name}")
async def flow_info(flow_name: str):
    try:
        flow = load_flow(flow_name)
        return {
            "name": flow.name,
            "description": flow.description,
            "operations": [operation.model_dump(exclude_none=True) for operation in flow.operations],
        }
    except FlowLoadError as exc:
        raise HTTPException(status_code=404, detail=str(exc))


@router.post("/flows/{flow_name}/run", status_code=202)
async def run_flow(flow_name: str, parameters: dict[str, str] = Body(default={})):
    manager = get_manager()
    try:
        state = manager.submit(flow_name, parameters)
        return {"execution_id": state.id, "status": "accepted"}
    except FlowParameterError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except FlowLoadError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except RuntimeError as exc:
        raise HTTPException(status_code=409, detail=str(exc))


@router.websocket("/ws")
async def run_flow_websocket(websocket: WebSocket):
    origin = websocket.headers.get("origin")
    if origin and "*" not in FRONTEND_ORIGINS and origin not in FRONTEND_ORIGINS:
        await _close_websocket(websocket, code=4403)
        return

    await websocket.accept()
    manager = None
    execution_id = None
    cancellation_task: asyncio.Task | None = None
    try:
        request = await websocket.receive_json()
        header_token = websocket.headers.get("authorization")
        message_token = request.get("token") if isinstance(request, dict) else None
        if API_AUTH_TOKEN and (
            header_token != f"Bearer {API_AUTH_TOKEN}" and message_token != API_AUTH_TOKEN
        ):
            await _send_websocket_json(websocket, {
                "type": "error",
                "message": "unauthorized",
            })
            await _close_websocket(websocket, code=4401)
            return

        if not isinstance(request, dict) or request.get("type") != "run_flow":
            await _send_websocket_json(websocket, {
                "type": "error",
                "message": "first WebSocket message must be a run_flow request",
            })
            await _close_websocket(websocket, code=4400)
            return

        flow_name = request.get("flow")
        arguments = request.get("arguments", {})
        if not isinstance(flow_name, str) or not isinstance(arguments, dict):
            await _send_websocket_json(websocket, {
                "type": "error",
                "message": "run_flow requires a flow name and an arguments object",
            })
            await _close_websocket(websocket, code=4400)
            return
        if any(not isinstance(key, str) or not isinstance(value, str) for key, value in arguments.items()):
            await _send_websocket_json(websocket, {
                "type": "error",
                "message": "flow arguments must be string values",
            })
            await _close_websocket(websocket, code=4400)
            return

        manager = get_manager()
        event_queue: asyncio.Queue = asyncio.Queue()
        state = await manager.submit_replacing(
            flow_name,
            arguments,
            event_queue=event_queue,
        )
        execution_id = state.id
        if not await _send_websocket_json(websocket, {
            "type": "flow_accepted",
            "execution_id": execution_id,
            "flow": flow_name,
            "status": "accepted",
            "arguments": arguments,
        }):
            return

        async def watch_cancellation():
            while True:
                try:
                    message = await websocket.receive_json()
                except WebSocketDisconnect:
                    return False
                if isinstance(message, dict) and message.get("type") == "cancel_flow":
                    await manager.cancel(execution_id)
                    return True

        cancellation_task = asyncio.create_task(watch_cancellation())
        while True:
            event_task = asyncio.create_task(event_queue.get())
            wait_tasks = {event_task}
            if cancellation_task:
                wait_tasks.add(cancellation_task)
            done, _ = await asyncio.wait(
                wait_tasks,
                return_when=asyncio.FIRST_COMPLETED,
            )
            if cancellation_task and cancellation_task in done:
                if not cancellation_task.result():
                    event_task.cancel()
                    await asyncio.gather(event_task, return_exceptions=True)
                    return
                cancellation_task = None
            if event_task not in done:
                continue
            event = event_task.result()
            if not await _send_websocket_json(websocket, event):
                return
            if event["type"] == "flow_terminated":
                await _close_websocket(websocket)
                return
    except WebSocketDisconnect:
        return
    except FlowParameterError as exc:
        await _send_websocket_json(websocket, {"type": "error", "message": str(exc)})
        await _close_websocket(websocket, code=4400)
    except FlowLoadError as exc:
        await _send_websocket_json(websocket, {"type": "error", "message": str(exc)})
        await _close_websocket(websocket, code=4404)
    except ValueError as exc:
        await _send_websocket_json(websocket, {"type": "error", "message": f"invalid request: {exc}"})
        await _close_websocket(websocket, code=4400)
    except RuntimeError as exc:
        await _send_websocket_json(websocket, {"type": "error", "message": str(exc)})
        await _close_websocket(websocket, code=4409)
    finally:
        if cancellation_task and not cancellation_task.done():
            cancellation_task.cancel()
            await asyncio.gather(cancellation_task, return_exceptions=True)
        if execution_id and manager:
            manager.detach_event_emitter(execution_id)


@router.get("/executions")
async def executions():
    manager = get_manager()
    return {"executions": [state.model_dump(mode="json") for state in manager.executions.values()]}


@router.get("/executions/{execution_id}")
async def execution_status(execution_id: str):
    manager = get_manager()
    state = manager.executions.get(execution_id)
    if not state:
        raise HTTPException(status_code=404, detail="execution not found")
    page = manager.browser.page
    if page:
        try:
            state.browser_url = page.url
            state.page_title = await page.title()
        except Exception:
            pass
    return state.model_dump(mode="json")


@router.post("/executions/{execution_id}/cancel")
async def cancel_execution(execution_id: str):
    manager = get_manager()
    if execution_id not in manager.executions:
        raise HTTPException(status_code=404, detail="execution not found")
    cancelled = await manager.cancel(execution_id)
    if not cancelled:
        raise HTTPException(status_code=409, detail="execution is not running")
    return {"execution_id": execution_id, "status": "cancelled"}


@router.post("/browser/profile/clear")
async def clear_browser_profile():
    manager = get_manager()
    if any(task and not task.done() for task in manager.tasks.values()):
        raise HTTPException(status_code=409, detail="cannot clear profile during an execution")
    await manager.browser.clear_profile()
    return {"status": "cleared"}


@router.get("/executions/{execution_id}/logs")
async def execution_logs(execution_id: str):
    manager = get_manager()
    if execution_id not in manager.executions:
        raise HTTPException(status_code=404, detail="execution not found")
    path = manager.log_path(execution_id)
    if not path.exists():
        return Response(content="", media_type="text/plain")
    return Response(content=path.read_text(encoding="utf-8"), media_type="text/plain")


@router.get("/executions/{execution_id}/trace")
async def execution_trace(execution_id: str):
    manager = get_manager()
    if execution_id not in manager.executions:
        raise HTTPException(status_code=404, detail="execution not found")
    path = TRACE_DIRECTORY / f"{execution_id}.zip"
    if not path.is_file():
        raise HTTPException(status_code=404, detail="trace is not available")
    return Response(
        content=path.read_bytes(),
        media_type="application/zip",
        headers={"Content-Disposition": f'attachment; filename="{execution_id}.zip"'},
    )
