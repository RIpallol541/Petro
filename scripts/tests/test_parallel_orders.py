"""
Parallel orders creation test using asyncio.
"""

from __future__ import annotations

import asyncio

import httpx

from scripts.tests.common import (
    ORDERS_URL,
    AuthContext,
    ensure_user_and_login,
    get_log_path,
    log_line,
    assert_result,
    finalize_test,
)
from scripts.tests.config import PARALLEL_ORDERS

TEST_NAME = "parallel_orders"
LOG_FILE = get_log_path("parallel_orders.log")


async def _create_order(session: httpx.AsyncClient, idx: int, token: str) -> bool:
    payload = {
        "amount": 5.0 + idx,
        "currency": "USD",
    }
    resp = await session.post(
        f"{ORDERS_URL}/orders",
        json=payload,
        headers={"Authorization": f"Bearer {token}"},
    )
    return resp.status_code in (200, 201)


async def _run_parallel(token: str) -> bool:
    async with httpx.AsyncClient(timeout=5.0, trust_env=False) as client:
        tasks = [_create_order(client, i, token) for i in range(PARALLEL_ORDERS)]
        results = await asyncio.gather(*tasks, return_exceptions=True)

    all_ok = True
    for i, res in enumerate(results):
        if isinstance(res, Exception):
            all_ok = False
            log_line(
                TEST_NAME,
                "ORDER",
                "ERROR",
                f"order {i} exception {type(res).__name__}: {res}",
                LOG_FILE,
            )
        else:
            ok = bool(res)
            all_ok = assert_result(
                TEST_NAME,
                ok,
                f"order_{i}",
                "created" if ok else "failed",
                LOG_FILE,
            ) and all_ok
    return all_ok


def main() -> None:
    log_line(TEST_NAME, "START", "INFO", f"Creating {PARALLEL_ORDERS} orders in parallel", LOG_FILE)
    with httpx.Client(timeout=5.0, trust_env=False) as client:
        auth: AuthContext = ensure_user_and_login(
            "parallel-orders@test.com",
            "secret123",
            client,
            TEST_NAME,
            LOG_FILE,
        )
    success = asyncio.run(_run_parallel(auth.token))
    finalize_test(TEST_NAME, success, LOG_FILE)


if __name__ == "__main__":
    main()

