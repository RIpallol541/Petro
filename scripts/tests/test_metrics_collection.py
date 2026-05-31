"""
Metrics collection test: Prometheus targets and /metrics endpoints.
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

TEST_NAME = "metrics_collection"
LOG_FILE = get_log_path("metrics_collection.log")

PROMETHEUS_URL = "http://localhost:9090"


def main() -> None:
    success = True

    log_line(TEST_NAME, "START", "INFO", "Checking /metrics and Prometheus targets", LOG_FILE)

    with httpx.Client(timeout=5.0, trust_env=False) as client:
        for name, base in {
            "users": USERS_URL,
            "orders": ORDERS_URL,
            "payments": PAYMENTS_URL,
            "analytics": ANALYTICS_URL,
        }.items():
            url = f"{base}/metrics"
            r = client.get(url)
            ok = r.status_code == 200 and "http_requests_total" in r.text
            success = (
                assert_result(
                    TEST_NAME,
                    ok,
                    f"{name}_metrics",
                    f"status={r.status_code}",
                    LOG_FILE,
                )
                and success
            )

        # Check Prometheus targets API
        try:
            rt = client.get(f"{PROMETHEUS_URL}/api/v1/targets")
            ok_t = rt.status_code == 200
            success = (
                assert_result(
                    TEST_NAME,
                    ok_t,
                    "prometheus_targets",
                    f"status={rt.status_code}",
                    LOG_FILE,
                )
                and success
            )
        except Exception as exc:  # noqa: BLE001
            success = (
                assert_result(
                    TEST_NAME,
                    False,
                    "prometheus_targets_exception",
                    f"exception {type(exc).__name__}: {exc}",
                    LOG_FILE,
                )
                and success
            )

    finalize_test(TEST_NAME, success, LOG_FILE)


if __name__ == "__main__":
    main()

