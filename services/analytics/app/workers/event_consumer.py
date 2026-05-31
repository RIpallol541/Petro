"""Consume order and payment events, update aggregates. Idempotent via processed_events."""
import logging
from sqlalchemy import text
from sqlalchemy.orm import sessionmaker, Session

logger = logging.getLogger(__name__)

_engine = None
_SessionLocal = None
_SUMMARY_KEY = "default"


def init_analytics_consumer(engine):
    global _engine, _SessionLocal
    _engine = engine
    _SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def _ensure_summary_row(session: Session):
    session.execute(
        text(
            "INSERT INTO analytics_summary (id, total_orders, total_payments, successful_payments, total_amount) "
            "VALUES (:id, 0, 0, 0, 0) ON CONFLICT (id) DO NOTHING"
        ),
        {"id": _SUMMARY_KEY},
    )


def _is_processed(session: Session, event_id: str) -> bool:
    r = session.execute(text("SELECT 1 FROM processed_events WHERE event_id = :eid"), {"eid": event_id})
    return r.scalar() is not None


def _mark_processed(session: Session, event_id: str):
    session.execute(
        text("INSERT INTO processed_events (id, event_id) VALUES (gen_random_uuid()::text, :eid)"),
        {"eid": event_id},
    )


def _on_order_created(session: Session, payload: dict):
    event_id = f"order_created_{payload.get('id', '')}"
    if _is_processed(session, event_id):
        return
    _ensure_summary_row(session)
    session.execute(
        text("UPDATE analytics_summary SET total_orders = total_orders + 1, updated_at = NOW() WHERE id = :id"),
        {"id": _SUMMARY_KEY},
    )
    _mark_processed(session, event_id)
    session.commit()


def _on_payment_succeeded(session: Session, payload: dict):
    event_id = f"payment_succeeded_{payload.get('payment_id', '')}"
    if _is_processed(session, event_id):
        return
    _ensure_summary_row(session)
    amount = payload.get("amount", 0) or 0
    session.execute(
        text(
            "UPDATE analytics_summary SET total_payments = total_payments + 1, "
            "successful_payments = successful_payments + 1, "
            "total_amount = total_amount + :amount, updated_at = NOW() WHERE id = :id"
        ),
        {"amount": amount, "id": _SUMMARY_KEY},
    )
    _mark_processed(session, event_id)
    session.commit()


def _on_payment_failed(session: Session, payload: dict):
    event_id = f"payment_failed_{payload.get('payment_id', '')}"
    if _is_processed(session, event_id):
        return
    _ensure_summary_row(session)
    session.execute(
        text("UPDATE analytics_summary SET total_payments = total_payments + 1, updated_at = NOW() WHERE id = :id"),
        {"id": _SUMMARY_KEY},
    )
    _mark_processed(session, event_id)
    session.commit()


def on_event(payload: dict, method, properties):
    routing_key = getattr(method, "routing_key", "")
    if not _SessionLocal:
        return
    session: Session = _SessionLocal()
    try:
        if routing_key == "order.created":
            _on_order_created(session, payload)
        elif routing_key == "payment.succeeded":
            _on_payment_succeeded(session, payload)
        elif routing_key == "payment.failed":
            _on_payment_failed(session, payload)
    except Exception as e:
        logger.exception("Analytics handler error: %s", e)
        session.rollback()
    finally:
        session.close()
