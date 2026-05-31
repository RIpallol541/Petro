"""Database session."""
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession
from sqlalchemy import create_engine
from app.core.settings import settings
from app.db.models import Base

_db_url = settings.database_url
_async_url = _db_url.replace("postgresql+psycopg2", "postgresql+asyncpg", 1) if "psycopg2" in _db_url else _db_url.replace("postgresql://", "postgresql+asyncpg://", 1)

engine = create_async_engine(_async_url, pool_pre_ping=True, echo=False)
async_session_factory = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)

# Sync engine for payment consumer thread
sync_engine = create_engine(_db_url, pool_pre_ping=True)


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
