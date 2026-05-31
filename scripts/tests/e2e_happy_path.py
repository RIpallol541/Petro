"""
End-to-end happy-path scenario:
- register user (idempotent)
- login
- create order
- wait for async payment processing
- query analytics summary

Writes detailed log to tests_output/e2e_happy_path.log and exits
with code 0 on PASS, 1 on FAIL.
"""

from __future__ import annotations

import sys
from pathlib import Path

import httpx

from scripts.tests import config
from scripts.tests.common import (
    ANALYTICS_URL,
    ORDERS_URL,
    USERS_URL,
    AuthContext,
    ensure_user_and_login,
    get_log_path,
    log_line,
    wait_for_order_status,
    assert_result,
    finalize_test,
)


TEST_NAME = "e2e_happy_path"
LOG_FILE = get_log_path("e2e_happy_path.log")


def main() -> None:
    success = True
    log_line(TEST_NAME, "START", "INFO", "Starting E2E happy-path test", LOG_FILE)

    try:
        with httpx.Client(timeout=config.REQUEST_TIMEOUT, trust_env=False) as client:
            # Register & login
            auth: AuthContext = ensure_user_and_login(
                config.TEST_USER_EMAIL,
                config.TEST_USER_PASSWORD,
                client,
                TEST_NAME,
                LOG_FILE,
            )

            headers = {"Authorization": f"Bearer {auth.token}"}

            # Create order
            create_url = f"{ORDERS_URL}/orders"
            log_line(
                TEST_NAME,
                "create_order",
                "INFO",
                f"POST {create_url}",
                LOG_FILE,
            )
            resp = client.post(
                create_url,
                json={"amount": 99.99, "currency": "USD"},
                headers=headers,
            )
            if not resp.is_success:
                success = assert_result(
                    TEST_NAME,
                    False,
                    "create_order",
                    f"Unexpected status {resp.status_code}: {resp.text}",
                    LOG_FILE,
                )
                finalize_test(TEST_NAME, success, LOG_FILE)
                return

            order = resp.json()
            order_id = order.get("id")
            log_line(
                TEST_NAME,
                "create_order",
                "PASS",
                f"Order created: {order_id}, status={order.get('status')}",
                LOG_FILE,
            )

            # Wait for async status update
            status = wait_for_order_status(
                order_id=order_id,
                token=auth.token,
                expected_statuses=["paid", "failed"],
                timeout_seconds=config.ORDER_WAIT_TIMEOUT,
                poll_interval=config.ORDER_POLL_INTERVAL,
                test_name=TEST_NAME,
                log_file=LOG_FILE,
            )
            if status is None:
                success = False
            else:
                success = assert_result(
                    TEST_NAME,
                    status in ("paid", "failed"),
                    "wait_order_final",
                    f"Final order status={status}",
                    LOG_FILE,
                )

            # Query analytics
            analytics_url = f"{ANALYTICS_URL}/analytics/summary"
            log_line(
                TEST_NAME,
                "analytics",
                "INFO",
                f"GET {analytics_url}",
                LOG_FILE,
            )
            resp = client.get(analytics_url)
            if resp.is_success:
                log_line(
                    TEST_NAME,
                    "analytics",
                    "PASS",
                    f"Summary: {resp.json()}",
                    LOG_FILE,
                )
            else:
                success = assert_result(
                    TEST_NAME,
                    False,
                    "analytics",
                    f"Unexpected status {resp.status_code}: {resp.text}",
                    LOG_FILE,
                )

    except Exception as exc:  # noqa: BLE001
        success = False
        log_line(
            TEST_NAME,
            "EXCEPTION",
            "FAIL",
            f"{type(exc).__name__}: {exc}",
            LOG_FILE,
        )

    finalize_test(TEST_NAME, success, LOG_FILE)


if __name__ == "__main__":
    main()

