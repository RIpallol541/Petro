"""
Graceful degradation test when Analytics service is down.
"""

from __future__ import annotations

import time

import httpx

from scripts.tests.common import (
    ORDERS_URL,
    ANALYTICS_URL,
    AuthContext,
    docker_compose,
    ensure_user_and_login,
    get_log_path,
    log_line,
    assert_result,
    finalize_test,
)

TEST_NAME = "analytics_failure"
LOG_FILE = get_log_path("analytics_failure.log")


def main() -> None:
    success = True

    log_line(TEST_NAME, "START", "INFO", "Stopping analytics container", LOG_FILE)
    docker_compose(["stop", "analytics"])
    time.sleep(5)

    with httpx.Client(timeout=5.0, trust_env=False) as client:
        auth: AuthContext = ensure_user_and_login(
            "analytics-down@test.com",
            "secret123",
            client,
            TEST_NAME,
            LOG_FILE,
        )
        headers = {"Authorization": f"Bearer {auth.token}"}
        log_line(TEST_NAME, "STEP", "INFO", "Create order while analytics is down", LOG_FILE)
        r = client.post(
            f"{ORDERS_URL}/orders",
            json={"amount": 10.0, "currency": "USD"},
            headers=headers,
        )
        ok = r.status_code in (200, 201)
        success = (
            assert_result(
                TEST_NAME,
                ok,
                "create_order_without_analytics",
                f"status={r.status_code} body={r.text[:200]}",
                LOG_FILE,
            )
            and success
        )

        # Analytics should be unavailable
        try:
            ra = client.get(f"{ANALYTICS_URL}/analytics/summary")
            ok_a = ra.status_code >= 500
            success = (
                assert_result(
                    TEST_NAME,
                    ok_a,
                    "analytics_expected_down",
                    f"status={ra.status_code}",
                    LOG_FILE,
                )
                and success
            )
        except Exception:  # noqa: BLE001
            # Also ok: connection error means service is down
            success = (
                assert_result(
                    TEST_NAME,
                    True,
                    "analytics_connection_error",
                    "analytics not reachable (expected)",
                    LOG_FILE,
                )
                and success
            )

    log_line(TEST_NAME, "STEP", "INFO", "Starting analytics container back", LOG_FILE)
    docker_compose(["start", "analytics"])
    time.sleep(10)

    finalize_test(TEST_NAME, success, LOG_FILE)


if __name__ == "__main__":
    main()

