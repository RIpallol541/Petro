"""
Full-system recovery test after restarting services.
"""

from __future__ import annotations

import time

from scripts.tests.common import (
    docker_compose,
    get_log_path,
    log_line,
    finalize_test,
)
from scripts.tests.e2e_happy_path import main as e2e_main

TEST_NAME = "recovery_after_restart"
LOG_FILE = get_log_path("recovery_after_restart.log")


def main() -> None:
    log_line(TEST_NAME, "START", "INFO", "Restarting all core services", LOG_FILE)
    docker_compose(["restart", "users", "orders", "payments", "analytics"])
    time.sleep(20)

    # Run happy path after restart
    try:
        e2e_main()
        success = True
    except SystemExit as exc:
        success = exc.code == 0
    except Exception as exc:  # noqa: BLE001
        log_line(
            TEST_NAME,
            "ERROR",
            "ERROR",
            f"Exception during e2e scenario: {type(exc).__name__}: {exc}",
            LOG_FILE,
        )
        success = False

    finalize_test(TEST_NAME, success, LOG_FILE)


if __name__ == "__main__":
    main()

