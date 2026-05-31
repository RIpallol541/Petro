"""Database session and engine."""
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine, async_sessionmaker
from sqlalchemy.orm import declarative_base

from app.core.settings import settings
from app.db.models import Base

# Sync URL for Alembic, async for app
_db_url = settings.database_url
if _db_url.startswith("postgresql+"):
    _async_url = _db_url.replace("postgresql+psycopg2", "postgresql+asyncpg", 1)
else:
    _async_url = _db_url.replace("postgresql://", "postgresql+asyncpg://", 1)

engine = create_async_engine(_async_url, pool_pre_ping=True, echo=False)
async_session_factory = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)


def get_session_factory():
    return async_session_factory


async def get_db():
    async with async_session_factory() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise
        finally:
            await session.close()
