"""Analytics API: GET summary."""
import time
from fastapi import APIRouter, Request
from pydantic import BaseModel
from sqlalchemy import select

from app.core.metrics import http_requests_total, http_request_duration, errors_total, db_errors_total
from app.db.models import AnalyticsSummary
from app.db.session import get_db
from sqlalchemy.ext.asyncio import AsyncSession
from fastapi import Depends

router = APIRouter(prefix="/analytics", tags=["analytics"])


def _record_request(request: Request, path: str, status_code: int, duration: float):
    http_requests_total.labels(method=request.method, path=path, status=status_code).inc()
    http_request_duration.labels(method=request.method, path=path).observe(duration)


class SummaryResponse(BaseModel):
    total_orders: int
    total_payments: int
    successful_payments: int
    total_amount: float
    conversion_rate: float  # successful_payments / total_orders if total_orders > 0 else 0


@router.get("/summary", response_model=SummaryResponse)
async def get_summary(
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    start = time.perf_counter()
    path = "/analytics/summary"
    try:
        result = await db.execute(select(AnalyticsSummary).where(AnalyticsSummary.id == "default"))
        row = result.scalar_one_or_none()
        if not row:
            _record_request(request, path, 200, time.perf_counter() - start)
            return SummaryResponse(
                total_orders=0,
                total_payments=0,
                successful_payments=0,
                total_amount=0.0,
                conversion_rate=0.0,
            )
        total_orders = row.total_orders or 0
        total_payments = row.total_payments or 0
        successful_payments = row.successful_payments or 0
        total_amount = float(row.total_amount or 0)
        conversion_rate = (successful_payments / total_orders) if total_orders else 0.0
        _record_request(request, path, 200, time.perf_counter() - start)
        return SummaryResponse(
            total_orders=total_orders,
            total_payments=total_payments,
            successful_payments=successful_payments,
            total_amount=total_amount,
            conversion_rate=round(conversion_rate, 4),
        )
    except Exception as e:
        db_errors_total.inc()
        errors_total.labels(type="summary").inc()
        _record_request(request, path, 500, time.perf_counter() - start)
        raise
