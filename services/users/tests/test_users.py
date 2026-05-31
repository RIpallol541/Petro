"""Unit tests for users service."""
import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_health(client: AsyncClient):
    r = await client.get("/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"


@pytest.mark.asyncio
async def test_register_and_login(client: AsyncClient):
    r = await client.post("/users/register", json={"email": "u1@test.com", "password": "secret"})
    assert r.status_code == 200
    data = r.json()
    assert "id" in data
    assert data["email"] == "u1@test.com"

    r2 = await client.post("/users/login", json={"email": "u1@test.com", "password": "secret"})
    assert r2.status_code == 200
    assert "access_token" in r2.json()


@pytest.mark.asyncio
async def test_me_requires_auth(client: AsyncClient):
    r = await client.get("/users/me")
    assert r.status_code == 401  # no auth header
