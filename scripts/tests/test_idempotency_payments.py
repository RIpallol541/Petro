"""
Idempotency test for Payments service.
"""

from __future__ import annotations

import uuid

import httpx

from scripts.tests.common import (
    PAYMENTS_URL,
    get_log_path,
    log_line,
    assert_result,
    finalize_test,
)

TEST_NAME = "idempotency_payments"
LOG_FILE = get_log_path("idempotency_payments.log")


def main() -> None:
    success = True

    log_line(TEST_NAME, "START", "INFO", "Checking Payments idempotency", LOG_FILE)

    idem_key = str(uuid.uuid4())
    payload = {
        "order_id": str(uuid.uuid4()),
        "amount": 123.45,
        "currency": "USD",
    }

    with httpx.Client(timeout=5.0, trust_env=False) as client:
        headers = {"Idempotency-Key": idem_key}

        # First call
        r1 = client.post(f"{PAYMENTS_URL}/payments", json=payload, headers=headers)
        ok1 = r1.status_code in (200, 201)
        success = (
            assert_result(
                TEST_NAME,
                ok1,
                "first_call",
                f"status={r1.status_code} body={r1.text[:200]}",
                LOG_FILE,
            )
            and success
        )

        # Second call with the same key
        r2 = client.post(f"{PAYMENTS_URL}/payments", json=payload, headers=headers)
        same_status = r2.status_code in (200, 201)
        same_body = r1.text == r2.text
        success = (
            assert_result(
                TEST_NAME,
                same_status and same_body,
                "second_call_same_key",
                f"status1={r1.status_code}, status2={r2.status_code}",
                LOG_FILE,
            )
            and success
        )

    finalize_test(TEST_NAME, success, LOG_FILE)


if __name__ == "__main__":
    main()

