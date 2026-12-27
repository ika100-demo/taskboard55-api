"""FastAPI entry point for taskboard55-api."""

from __future__ import annotations

import os
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import anyio.to_thread
import structlog
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse, Response
from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor
from prometheus_client import CONTENT_TYPE_LATEST, generate_latest
from pydantic import BaseModel

from . import __version__
from .logging_config import configure_logging
from .metrics import MetricsMiddleware
from .tasks import TaskStorageUnavailable, get_task_store, reset_task_store
from .tasks import router as tasks_router
from .tracing import configure_tracing, tracing_enabled

configure_logging(level=os.environ.get("LOG_LEVEL", "INFO"))
if tracing_enabled():
    configure_tracing()

log = structlog.get_logger()


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    """Attempt the schema at startup without blocking it; release the pool at shutdown."""
    try:
        await anyio.to_thread.run_sync(get_task_store().ensure_schema)
    except TaskStorageUnavailable:
        log.warning("task_schema_deferred")
    yield
    reset_task_store()


app = FastAPI(title="taskboard55-api", version=__version__, lifespan=lifespan)


@app.exception_handler(TaskStorageUnavailable)
async def task_storage_unavailable_handler(
    _request: Request, _exc: TaskStorageUnavailable
) -> JSONResponse:
    """Answer a storage outage with 503."""
    return JSONResponse(status_code=503, content={"detail": "Task storage unavailable"})


app.add_middleware(MetricsMiddleware)
app.include_router(tasks_router)
if tracing_enabled():
    FastAPIInstrumentor.instrument_app(app)


class HealthResponse(BaseModel):
    status: str


@app.get("/health", response_model=HealthResponse)
def health() -> HealthResponse:
    """Liveness probe — returns 200 as long as the process is responding."""
    return HealthResponse(status="ok")


@app.get("/ready", response_model=HealthResponse)
def ready() -> HealthResponse:
    """Readiness probe — returns 200 when the service is ready to accept traffic."""
    return HealthResponse(status="ready")


@app.get("/ping")
def ping() -> dict[str, str]:
    """Simple ping endpoint."""
    return {"pong": "taskboard55-api"}


@app.get("/metrics")
def metrics() -> Response:
    """Prometheus scrape endpoint."""
    return Response(content=generate_latest(), media_type=CONTENT_TYPE_LATEST)
