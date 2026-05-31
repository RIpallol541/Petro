"""SQLAlchemy models for Analytics service."""
import uuid
from sqlalchemy import String, DateTime, Numeric, Integer, func
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass


def gen_uuid():
    return str(uuid.uuid4())


class ProcessedEvent(Base):
    """Idempotency: do not process same event twice."""
    __tablename__ = "processed_events"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=gen_uuid)
    event_id: Mapped[str] = mapped_column(String(255), unique=True, nullable=False, index=True)
    created_at: Mapped[DateTime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class AnalyticsSummary(Base):
    """Aggregated counters for dashboard."""
    __tablename__ = "analytics_summary"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=gen_uuid)
    total_orders: Mapped[int] = mapped_column(Integer, default=0)
    total_payments: Mapped[int] = mapped_column(Integer, default=0)
    successful_payments: Mapped[int] = mapped_column(Integer, default=0)
    total_amount: Mapped[float] = mapped_column(Numeric(14, 2), default=0)
    updated_at: Mapped[DateTime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
