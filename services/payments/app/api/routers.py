"""Payments API: create payment (idempotent), get payment. Mock provider, publish events."""
import time
import random
from decimal import Decimal
from fastapi import APIRouter, Depends, HTTPException, status, Request, Header
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.settings import settings
from app.core.metrics import http_requests_total, http_request_duration, errors_total, db_errors_total
from app.db.models import Payment
from app.db.session import get_db
from libs.common.request_id import get_request_id
from libs.common.messaging import (
    connect,
    setup_exchanges,
    publish,
    EXCHANGE_PAYMENTS,
    ROUTING_PAYMENT_SUCCEEDED,
    ROUTING_PAYMENT_FAILED,
)

router = APIRouter(prefix="/payments", tags=["payments"])


def _record_request(request: Request, path: str, status_code: int, duration: float):
    http_requests_total.labels(method=request.method, path=path, status=status_code).inc()
    http_request_duration.labels(method=request.method, path=path).observe(duration)


class CreatePaymentRequest(BaseModel):
    order_id: str
    amount: float
    currency: str = "USD"
    user_id: str | None = None


class PaymentResponse(BaseModel):
    id: str
    order_id: str
    amount: float
    currency: str
    status: str
    created_at: str

    class Config:
        from_attributes = True


def _mock_provider_success() -> bool:
    return random.random() < settings.mock_provider_success_rate


@router.post("", response_model=PaymentResponse)
async def create_payment(
    body: CreatePaymentRequest,
    request: Request,
    idempotency_key: str = Header(..., alias="Idempotency-Key"),
    db: AsyncSession = Depends(get_db),
):
    start = time.perf_counter()
    path = "/payments"
    request_id = get_request_id(request)
    try:
        # Idempotency: return existing if same key
        result = await db.execute(select(Payment).where(Payment.idempotency_key == idempotency_key))
        existing = result.scalar_one_or_none()
        if existing:
            _record_request(request, path, 200, time.perf_counter() - start)
            return PaymentResponse(
                id=existing.id,
                order_id=existing.order_id,
                amount=float(existing.amount),
                currency=existing.currency,
                status=existing.status,
                created_at=existing.created_at.isoformat() if existing.created_at else "",
            )

        payment = Payment(
            order_id=body.order_id,
            amount=Decimal(str(body.amount)),
            currency=body.currency,
            status="pending",
            idempotency_key=idempotency_key,
        )
        db.add(payment)
        await db.flush()
        await db.refresh(payment)

        # Mock provider
        success = _mock_provider_success()
        payment.status = "succeeded" if success else "failed"
        await db.flush()

        # Publish event (do not fail request if RabbitMQ down)
        try:
            conn, ch = connect(
                settings.rabbitmq_host,
                settings.rabbitmq_port,
                settings.rabbitmq_user,
                settings.rabbitmq_password,
                settings.rabbitmq_vhost,
            )
            setup_exchanges(ch)
            rk = ROUTING_PAYMENT_SUCCEEDED if success else ROUTING_PAYMENT_FAILED
            publish(
                ch,
                EXCHANGE_PAYMENTS,
                rk,
                {
                    "order_id": body.order_id,
                    "status": "succeeded" if success else "failed",
                    "payment_id": payment.id,
                    "amount": float(payment.amount),
                },
                request_id=request_id,
            )
            conn.close()
        except Exception:
            pass

        _record_request(request, path, 201, time.perf_counter() - start)
        return PaymentResponse(
            id=payment.id,
            order_id=payment.order_id,
            amount=float(payment.amount),
            currency=payment.currency,
            status=payment.status,
            created_at=payment.created_at.isoformat() if payment.created_at else "",
        )
    except HTTPException:
        raise
    except Exception as e:
        db_errors_total.inc()
        errors_total.labels(type="create_payment").inc()
        _record_request(request, path, 500, time.perf_counter() - start)
        raise HTTPException(status_code=500, detail="Payment failed") from e


@router.get("/{payment_id}", response_model=PaymentResponse)
async def get_payment(
    payment_id: str,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    start = time.perf_counter()
    path = f"/payments/{payment_id}"
    try:
        result = await db.execute(select(Payment).where(Payment.id == payment_id))
        payment = result.scalar_one_or_none()
        if not payment:
            _record_request(request, path, 404, time.perf_counter() - start)
            raise HTTPException(status_code=404, detail="Payment not found")
        _record_request(request, path, 200, time.perf_counter() - start)
        return PaymentResponse(
            id=payment.id,
            order_id=payment.order_id,
            amount=float(payment.amount),
            currency=payment.currency,
            status=payment.status,
            created_at=payment.created_at.isoformat() if payment.created_at else "",
        )
    except HTTPException:
        raise
    except Exception as e:
        db_errors_total.inc()
        errors_total.labels(type="get_payment").inc()
        _record_request(request, path, 500, time.perf_counter() - start)
        raise HTTPException(status_code=500, detail="Failed") from e
