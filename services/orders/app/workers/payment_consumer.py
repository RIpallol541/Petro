"""Consume payment events and update order status (runs in background thread)."""
import logging
import threading
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker, Session

logger = logging.getLogger(__name__)

# Injected by main
_engine = None
_SessionLocal = None


def init_payment_consumer(engine):
    global _engine, _SessionLocal
    _engine = engine
    _SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def _update_order_status(order_id: str, status: str):
    if not _SessionLocal:
        return
    session: Session = _SessionLocal()
    try:
        session.execute(
            text("UPDATE orders SET status = :status, updated_at = NOW() WHERE id = :id"),
            {"status": status, "id": order_id},
        )
        session.commit()
    except Exception as e:
        logger.exception("Failed to update order %s: %s", order_id, e)
        session.rollback()
    finally:
        session.close()


def on_payment_message(payload: dict, method, properties):
    """Handle payment.succeeded / payment.failed from RabbitMQ."""
    order_id = payload.get("order_id")
    status = payload.get("status")  # paid | failed
    if not order_id or not status:
        return
    if status == "succeeded":
        _update_order_status(order_id, "paid")
    elif status == "failed":
        _update_order_status(order_id, "failed")
