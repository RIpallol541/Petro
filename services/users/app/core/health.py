"""Health and readiness checks."""
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_session_factory


async def check_db() -> bool:
    try:
        factory = get_session_factory()
        async with factory() as session:
            await session.execute(text("SELECT 1"))
        return True
    except Exception:
        return False


def get_health_status():
    return {"status": "ok"}


async def get_ready_status():
    db_ok = await check_db()
    return {"status": "ready" if db_ok else "not_ready", "database": "up" if db_ok else "down"}
