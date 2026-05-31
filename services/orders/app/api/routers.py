"""Orders API: create and get orders, sync call to Payments, publish OrderCreated."""
import time
from decimal import Decimal
from fastapi import APIRouter, Depends, HTTPException, status, Request
from libs.common.logging import get_logger
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
import httpx
import anyio
from libs.common.http_client import (
    create_http_client,
    with_retry_async,
    create_circuit_breaker,
    CircuitBreakerError,
)
from app.api.deps import get_current_user_id
from app.core.settings import settings
from app.core.metrics import (
    http_requests_total,
    http_request_duration,
    errors_total,
    db_errors_total,
    external_requests_total,
)
from app.db.models import Order, OrderStatus
from app.db.session import get_db
from libs.common.request_id import get_request_id
from libs.common.messaging import (
    connect,
    setup_exchanges,
    publish,
    EXCHANGE_ORDERS,
    ROUTING_ORDER_CREATED,
)

router = APIRouter(prefix="/orders", tags=["orders"])
logger = get_logger("orders.api")

# HTTP client for Payments with short demo timeout.
_http_client = create_http_client(timeout=1.5, request_id_header=None)
_payments_cb = create_circuit_breaker(name="payments", fail_max=5)


def _sync_call_payments(payload: dict, idempotency_key: str, request_id: str) -> httpx.Response:
    """Synchronous call to Payments wrapped by pybreaker, executed in a thread."""
    headers = {"X-Request-ID": request_id, "Idempotency-Key": idempotency_key}
    with httpx.Client(timeout=1.5, headers=headers) as client:
        # Используем публичный sync-API pybreaker, чтобы корректно обновлять состояние
        return _payments_cb.call(
            client.post,
            f"{settings.payments_url}/payments",
            json=payload,
        )


@with_retry_async(attempts=2, min_wait=0.2, max_wait=0.8)
async def _call_payments_with_retry(payload: dict, idempotency_key: str, request_id: str):
    """Call Payments API with circuit breaker; retry decorator applies to this async function."""
    # Выполняем синхронный вызов с pybreaker в отдельном потоке, чтобы не блокировать event loop
    return await anyio.to_thread.run_sync(_sync_call_payments, payload, idempotency_key, request_id)



def _record_request(request: Request, path: str, status_code: int, duration: float):
    http_requests_total.labels(method=request.method, path=path, status=status_code).inc()
    http_request_duration.labels(method=request.method, path=path).observe(duration)


class CreateOrderRequest(BaseModel):
    amount: float
    currency: str = "USD"


class OrderResponse(BaseModel):
    id: str
    user_id: str
    amount: float
    currency: str
    status: str
    payment_id: str | None
    created_at: str

    class Config:
        from_attributes = True


@router.post("", response_model=OrderResponse)
async def create_order(
    body: CreateOrderRequest,
    request: Request,
    user_id: str = Depends(get_current_user_id),
    db: AsyncSession = Depends(get_db),
):
    start = time.perf_counter()
    path = "/orders"
    request_id = get_request_id(request)
    order = None
    try:
        order = Order(
            user_id=user_id,
            amount=Decimal(str(body.amount)),
            currency=body.currency,
            status=OrderStatus.PENDING.value,
        )
        db.add(order)
        await db.flush()
        await db.refresh(order)

        # Sync call to Payments with circuit breaker and retry (only on HTTP call)
        payload = {
            "order_id": order.id,
            "amount": body.amount,
            "currency": body.currency,
            "user_id": user_id,
        }
        try:
            resp = await _call_payments_with_retry(
                payload, order.id, request_id
            )
            external_requests_total.labels(target="payments", status=resp.status_code).inc()
            if resp.status_code >= 400:
                order.status = OrderStatus.FAILED.value
                await db.flush()
                _record_request(request, path, 502, time.perf_counter() - start)
                raise HTTPException(status_code=502, detail="Payment service error")
            data = resp.json()
            order.payment_id = data.get("id")
            # Обновляем статус заказа сразу по результату платежа, чтобы не ждать фонового consumer'а
            payment_status = data.get("status")
            if payment_status == "succeeded":
                order.status = OrderStatus.PAID.value
            elif payment_status == "failed":
                order.status = OrderStatus.FAILED.value
            await db.flush()
        except CircuitBreakerError:
            errors_total.labels(type="circuit_breaker").inc()
            _record_request(request, path, 503, time.perf_counter() - start)
            raise HTTPException(status_code=503, detail="Payments temporarily unavailable")
        except (httpx.RequestError, httpx.TimeoutException) as e:
            external_requests_total.labels(target="payments", status="error").inc()
            order.status = OrderStatus.FAILED.value
            await db.flush()
            _record_request(request, path, 502, time.perf_counter() - start)
            raise HTTPException(status_code=502, detail="Payments unreachable") from e

        # Async publish OrderCreated (do not fail request if RabbitMQ down)
        try:
            conn, ch = connect(
                settings.rabbitmq_host,
                settings.rabbitmq_port,
                settings.rabbitmq_user,
                settings.rabbitmq_password,
                settings.rabbitmq_vhost,
            )
            setup_exchanges(ch)
            publish(
                ch,
                EXCHANGE_ORDERS,
                ROUTING_ORDER_CREATED,
                {"id": order.id, "user_id": user_id, "amount": float(order.amount), "currency": order.currency},
                request_id=request_id,
            )
            conn.close()
        except Exception:
            pass  # Graceful degradation: analytics will miss event

        _record_request(request, path, 201, time.perf_counter() - start)
        return OrderResponse(
            id=order.id,
            user_id=order.user_id,
            amount=float(order.amount),
            currency=order.currency,
            status=order.status,
            payment_id=order.payment_id,
            created_at=order.created_at.isoformat() if order.created_at else "",
        )
    except HTTPException:
        raise
    except Exception as e:
        # Логируем полную трассировку в stdout
        logger.error("create_order failed", exc_info=True)
        db_errors_total.inc()
        errors_total.labels(type="create_order").inc()
        _record_request(request, path, 500, time.perf_counter() - start)
        raise HTTPException(status_code=500, detail="Order creation failed") from e


@router.get("/{order_id}", response_model=OrderResponse)
async def get_order(
    order_id: str,
    request: Request,
    user_id: str = Depends(get_current_user_id),
    db: AsyncSession = Depends(get_db),
):
    start = time.perf_counter()
    path = f"/orders/{order_id}"
    try:
        result = await db.execute(select(Order).where(Order.id == order_id, Order.user_id == user_id))
        order = result.scalar_one_or_none()
        if not order:
            _record_request(request, path, 404, time.perf_counter() - start)
            raise HTTPException(status_code=404, detail="Order not found")
        _record_request(request, path, 200, time.perf_counter() - start)
        return OrderResponse(
            id=order.id,
            user_id=order.user_id,
            amount=float(order.amount),
            currency=order.currency,
            status=order.status,
            payment_id=order.payment_id,
            created_at=order.created_at.isoformat() if order.created_at else "",
        )
    except HTTPException:
        raise
    except Exception as e:
        db_errors_total.inc()
        errors_total.labels(type="get_order").inc()
        _record_request(request, path, 500, time.perf_counter() - start)
        raise HTTPException(status_code=500, detail="Failed") from e


@router.get("", response_model=list[OrderResponse])
async def list_orders(
    request: Request,
    user_id: str = Depends(get_current_user_id),
    db: AsyncSession = Depends(get_db),
):
    start = time.perf_counter()
    path = "/orders"
    try:
        result = await db.execute(select(Order).where(Order.user_id == user_id).order_by(Order.created_at.desc()))
        orders = result.scalars().all()
        _record_request(request, path, 200, time.perf_counter() - start)
        return [
            OrderResponse(
                id=o.id,
                user_id=o.user_id,
                amount=float(o.amount),
                currency=o.currency,
                status=o.status,
                payment_id=o.payment_id,
                created_at=o.created_at.isoformat() if o.created_at else "",
            )
            for o in orders
        ]
    except Exception as e:
        db_errors_total.inc()
        errors_total.labels(type="list_orders").inc()
        _record_request(request, path, 500, time.perf_counter() - start)
        raise HTTPException(status_code=500, detail="Failed") from e
