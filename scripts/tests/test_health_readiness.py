"""
Health / readiness / metrics test for all services.
"""

from __future__ import annotations

import httpx

from scripts.tests.common import (
    USERS_URL,
    ORDERS_URL,
    PAYMENTS_URL,
    ANALYTICS_URL,
    get_log_path,
    log_line,
    assert_result,
    finalize_test,
)

TEST_NAME = "health_readiness"
LOG_FILE = get_log_path("health_readiness.log")


def main() -> None:
    success = True
    services = {
        "users": USERS_URL,
        "orders": ORDERS_URL,
        "payments": PAYMENTS_URL,
        "analytics": ANALYTICS_URL,
    }

    log_line(TEST_NAME, "START", "INFO", "Checking /health, /ready, /metrics", LOG_FILE)

    with httpx.Client(timeout=5.0, trust_env=False) as client:
        for name, base in services.items():
            for path in ("/health", "/ready", "/metrics"):
                url = f"{base}{path}"
                step = f"{name}{path}"
                try:
                    resp = client.get(url)
                    ok = resp.status_code == 200
                    success = (
                        assert_result(
                            TEST_NAME,
                            ok,
                            step,
                            f"status={resp.status_code}",
                            LOG_FILE,
                        )
                        and success
                    )
                except Exception as exc:  # noqa: BLE001
                    success = (
                        assert_result(
                            TEST_NAME,
                            False,
                            step,
                            f"exception {type(exc).__name__}: {exc}",
                            LOG_FILE,
                        )
                        and success
                    )

    finalize_test(TEST_NAME, success, LOG_FILE)


if __name__ == "__main__":
    main()

