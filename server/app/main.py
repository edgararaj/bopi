from contextlib import asynccontextmanager
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import router, attach_manager
from app.config import API_AUTH_TOKEN, FRONTEND_ORIGINS
from app.engine.manager import ExecutionManager


manager = ExecutionManager()


@asynccontextmanager
async def lifespan(app: FastAPI):
    attach_manager(manager)
    manager.cleanup()
    yield
    await manager.shutdown()


app = FastAPI(
    title="Playwright Automation Server",
    version="1.0.0",
    lifespan=lifespan,
)

@app.middleware("http")
async def authentication(request: Request, call_next):
    if API_AUTH_TOKEN:
        supplied = request.headers.get("authorization", "")
        if supplied != f"Bearer {API_AUTH_TOKEN}":
            return JSONResponse(status_code=401, content={"detail": "unauthorized"})
    return await call_next(request)


app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"] if "*" in FRONTEND_ORIGINS else sorted(FRONTEND_ORIGINS),
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(router)
