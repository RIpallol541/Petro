"""
Payments failure, retries and circuit breaker behaviour.
"""

from __future__ import annotations

import time
import uuid

import httpx

from scripts.tests.common import (
    ORDERS_URL,
    PAYMENTS_URL,
    AuthContext,
    docker_compose,
    ensure_user_and_login,
    get_log_path,
    log_line,
    assert_result,
    finalize_test,
)

TEST_NAME = "payments_failure_retry_cb"
LOG_FILE = get_log_path("payments_failure_retry_cb.log")


def main() -> None:
    success = True

    log_line(TEST_NAME, "START", "INFO", "Stopping payments container to emulate failure", LOG_FILE)
    docker_compose(["stop", "payments"])
    time.sleep(5)

    with httpx.Client(timeout=5.0, trust_env=False) as client:
        auth: AuthContext = ensure_user_and_login(
            "payments-down@test.com",
            "secret123",
            client,
            TEST_NAME,
            LOG_FILE,
        )
        headers = {"Authorization": f"Bearer {auth.token}"}
        # Create order which will trigger call to Payments
        order_payload = {
            "amount": 10.0,
            "currency": "USD",
        }
        log_line(TEST_NAME, "STEP", "INFO", "Create order while payments is down", LOG_FILE)

        try:
            r = client.post(f"{ORDERS_URL}/orders", json=order_payload, headers=headers)
            # We expect some 5xx or 4xx here due to payments being down; the important thing is that
            # Orders does not hang forever.
            ok = r.status_code >= 400
            success = (
                assert_result(
                    TEST_NAME,
                    ok,
                    "order_fails_fast_when_payments_down",
                    f"status={r.status_code}",
                    LOG_FILE,
                )
                and success
            )
        except Exception as exc:  # noqa: BLE001
            success = (
                assert_result(
                    TEST_NAME,
                    False,
                    "order_request_exception",
                    f"exception {type(exc).__name__}: {exc}",
                    LOG_FILE,
                )
                and success
            )

    # Start payments back and check that it works again
    log_line(TEST_NAME, "STEP", "INFO", "Starting payments container back", LOG_FILE)
    docker_compose(["start", "payments"])
    time.sleep(10)

    with httpx.Client(timeout=5.0, trust_env=False) as client:
        payment_payload = {
            "order_id": str(uuid.uuid4()),
            "amount": 42.0,
            "currency": "USD",
        }
        r_ok = client.post(
            f"{PAYMENTS_URL}/payments",
            json=payment_payload,
            headers={"Idempotency-Key": str(uuid.uuid4())},
        )
        ok2 = r_ok.status_code in (200, 201)
        success = (
            assert_result(
                TEST_NAME,
                ok2,
                "payments_recovers_after_restart",
                f"status={r_ok.status_code}",
                LOG_FILE,
            )
            and success
        )

    finalize_test(TEST_NAME, success, LOG_FILE)


if __name__ == "__main__":
    main()

