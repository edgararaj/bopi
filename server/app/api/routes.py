from fastapi import APIRouter, Body, HTTPException, Response

from app.engine.manager import ExecutionManager
from app.flows.loader import list_flows, load_flow, FlowLoadError
from app.config import TRACE_DIRECTORY


router = APIRouter()
_manager: ExecutionManager | None = None


def attach_manager(manager: ExecutionManager) -> None:
    global _manager
    _manager = manager


def get_manager() -> ExecutionManager:
    if _manager is None:
        raise RuntimeError("execution manager is not initialized")
    return _manager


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
    except FlowLoadError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except RuntimeError as exc:
        raise HTTPException(status_code=409, detail=str(exc))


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
