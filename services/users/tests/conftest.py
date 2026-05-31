"""Pytest configuration and fixtures for users service."""
import os
import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession
from sqlalchemy.pool import StaticPool

os.environ.setdefault("DATABASE_URL", "postgresql+psycopg2://users:users@localhost:5432/users_test")

from app.main import app
from app.db.session import get_db
from app.db.models import Base


@pytest.fixture
async def db_engine():
    url = os.environ.get("DATABASE_URL", "postgresql+psycopg2://users:users@localhost:5432/users_test")
    async_url = url.replace("postgresql+psycopg2", "postgresql+asyncpg", 1)
    engine = create_async_engine(async_url, poolclass=StaticPool)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield engine
    await engine.dispose()


@pytest.fixture
async def db_session(db_engine):
    factory = async_sessionmaker(db_engine, class_=AsyncSession, expire_on_commit=False)
    async with factory() as session:
        yield session


@pytest.fixture
async def client(db_session):
    async def override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = override_get_db
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac
    app.dependency_overrides.clear()
