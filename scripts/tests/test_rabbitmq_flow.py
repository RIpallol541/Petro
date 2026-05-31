"""
RabbitMQ flow test: order -> payment event -> analytics.
"""

from __future__ import annotations

import time
import uuid

import httpx

from scripts.tests.common import (
    ORDERS_URL,
    ANALYTICS_URL,
    AuthContext,
    ensure_user_and_login,
    get_log_path,
    log_line,
    assert_result,
    finalize_test,
)

TEST_NAME = "rabbitmq_flow"
LOG_FILE = get_log_path("rabbitmq_flow.log")


def main() -> None:
    success = True

    with httpx.Client(timeout=5.0, trust_env=False) as client:
        auth: AuthContext = ensure_user_and_login(
            f"rmq-{uuid.uuid4()}@test.com",
            "secret123",
            client,
            TEST_NAME,
            LOG_FILE,
        )
        headers = {"Authorization": f"Bearer {auth.token}"}
        log_line(TEST_NAME, "START", "INFO", "Creating order to trigger RabbitMQ events", LOG_FILE)
        r = client.post(
            f"{ORDERS_URL}/orders",
            json={"amount": 7.0, "currency": "USD"},
            headers=headers,
        )
        ok = r.status_code in (200, 201)
        success = (
            assert_result(
                TEST_NAME,
                ok,
                "create_order",
                f"status={r.status_code}",
                LOG_FILE,
            )
            and success
        )
        if not ok:
            finalize_test(TEST_NAME, False, LOG_FILE)
            return

        log_line(TEST_NAME, "STEP", "INFO", "Waiting for analytics consumer to process events", LOG_FILE)
        time.sleep(10)

        ra = client.get(f"{ANALYTICS_URL}/analytics/summary")
        ok_a = ra.status_code == 200
        success = (
            assert_result(
                TEST_NAME,
                ok_a,
                "analytics_summary",
                f"status={ra.status_code} body={ra.text[:200]}",
                LOG_FILE,
            )
            and success
        )

    finalize_test(TEST_NAME, success, LOG_FILE)


if __name__ == "__main__":
    main()

