"""Users service FastAPI application."""
import logging
import sys

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from prometheus_client import make_asgi_app

# Ensure libs is on path when running in container
sys.path.insert(0, "/app")

from libs.common.logging import get_logger
from libs.common.request_id import RequestIdMiddleware
from app.api.routers import router
from app.core.health import get_health_status, get_ready_status
from app.core.settings import settings

logger = get_logger("users")

app = FastAPI(title="Users Service", version="1.0.0")
app.add_middleware(RequestIdMiddleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:8080", "http://127.0.0.1:8080"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
async def startup():
    logger.info("Users service starting", extra={"database_url": settings.database_url[:30] + "..."})


@app.get("/health")
def health():
    return get_health_status()


@app.get("/ready")
async def ready():
    status = await get_ready_status()
    code = 200 if status.get("status") == "ready" else 503
    return JSONResponse(content=status, status_code=code)


app.mount("/metrics", make_asgi_app())


app.include_router(router)
