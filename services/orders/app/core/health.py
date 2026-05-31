"""Health and readiness: DB + optional RabbitMQ check."""
from sqlalchemy import text
from app.db.session import get_session_factory
from app.core.settings import settings
import pika

async def check_db() -> bool:
    try:
        factory = get_session_factory()
        async with factory() as session:
            await session.execute(text("SELECT 1"))
        return True
    except Exception:
        return False


def check_rabbitmq() -> bool:
    try:
        params = pika.ConnectionParameters(
            host=settings.rabbitmq_host,
            port=settings.rabbitmq_port,
            credentials=pika.PlainCredentials(settings.rabbitmq_user, settings.rabbitmq_password),
            virtual_host=settings.rabbitmq_vhost,
            connection_attempts=1,
            socket_timeout=2,
        )
        conn = pika.BlockingConnection(params)
        conn.close()
        return True
    except Exception:
        return False


def get_health_status():
    return {"status": "ok"}


async def get_ready_status():
    db_ok = await check_db()
    rmq_ok = check_rabbitmq()
    ready = db_ok and rmq_ok
    return {
        "status": "ready" if ready else "not_ready",
        "database": "up" if db_ok else "down",
        "rabbitmq": "up" if rmq_ok else "down",
    }
