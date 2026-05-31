"""Orders service FastAPI application."""
import sys
import logging
import threading

sys.path.insert(0, "/app")

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from prometheus_client import make_asgi_app

from libs.common.logging import get_logger
from libs.common.request_id import RequestIdMiddleware
from libs.common.messaging import (
    connect,
    setup_exchanges,
    bind_queue_to_exchange,
    consume,
    EXCHANGE_PAYMENTS,
    ROUTING_PAYMENT_SUCCEEDED,
    ROUTING_PAYMENT_FAILED,
)
from app.api.routers import router
from app.core.health import get_health_status, get_ready_status
from app.core.settings import settings
from app.db.session import sync_engine
from app.workers.payment_consumer import init_payment_consumer, on_payment_message

logger = get_logger("orders")

app = FastAPI(title="Orders Service", version="1.0.0")
app.add_middleware(RequestIdMiddleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:8080", "http://127.0.0.1:8080"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

QUEUE_ORDERS_PAYMENTS = "orders_payment_events"


def run_payment_consumer():
    try:
        conn, ch = connect(
            settings.rabbitmq_host,
            settings.rabbitmq_port,
            settings.rabbitmq_user,
            settings.rabbitmq_password,
            settings.rabbitmq_vhost,
        )
        setup_exchanges(ch)
        bind_queue_to_exchange(ch, QUEUE_ORDERS_PAYMENTS, EXCHANGE_PAYMENTS, [ROUTING_PAYMENT_SUCCEEDED, ROUTING_PAYMENT_FAILED])
        consume(ch, QUEUE_ORDERS_PAYMENTS, on_payment_message)
    except Exception as e:
        logger.exception("Payment consumer died: %s", e)


@app.on_event("startup")
async def startup():
    init_payment_consumer(sync_engine)
    th = threading.Thread(target=run_payment_consumer, daemon=True)
    th.start()
    logger.info("Orders service started; payment consumer thread running")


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
