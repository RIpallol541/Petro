"""Analytics service FastAPI application."""
import sys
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
    consume,
    EXCHANGE_ORDERS,
    EXCHANGE_PAYMENTS,
    ROUTING_ORDER_CREATED,
    ROUTING_PAYMENT_SUCCEEDED,
    ROUTING_PAYMENT_FAILED,
)
from app.api.routers import router
from app.core.health import get_health_status, get_ready_status
from app.core.settings import settings
from app.db.session import sync_engine
from app.workers.event_consumer import init_analytics_consumer, on_event

logger = get_logger("analytics")

app = FastAPI(title="Analytics Service", version="1.0.0")
app.add_middleware(RequestIdMiddleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:8080", "http://127.0.0.1:8080"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

QUEUE_ANALYTICS = "analytics_events"


def _make_handler(rk):
    def handler(payload, method, properties):
        on_event(payload, method, properties)
    return handler


def run_consumer():
    try:
        conn, ch = connect(
            settings.rabbitmq_host,
            settings.rabbitmq_port,
            settings.rabbitmq_user,
            settings.rabbitmq_password,
            settings.rabbitmq_vhost,
        )
        setup_exchanges(ch)
        ch.queue_declare(queue=QUEUE_ANALYTICS, durable=True)
        ch.queue_bind(exchange=EXCHANGE_ORDERS, queue=QUEUE_ANALYTICS, routing_key=ROUTING_ORDER_CREATED)
        ch.queue_bind(exchange=EXCHANGE_PAYMENTS, queue=QUEUE_ANALYTICS, routing_key=ROUTING_PAYMENT_SUCCEEDED)
        ch.queue_bind(exchange=EXCHANGE_PAYMENTS, queue=QUEUE_ANALYTICS, routing_key=ROUTING_PAYMENT_FAILED)
        consume(ch, QUEUE_ANALYTICS, on_event)
    except Exception as e:
        logger.exception("Analytics consumer died: %s", e)


@app.on_event("startup")
async def startup():
    init_analytics_consumer(sync_engine)
    th = threading.Thread(target=run_consumer, daemon=True)
    th.start()
    logger.info("Analytics service started; event consumer running")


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
