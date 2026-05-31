
"""
Common helpers for test scripts.

All tests share:
- base URLs (can be overridden via environment variables)
- logging helpers writing to tests_output/*
- helpers for user registration/login and order status polling
- helpers to run docker CLI commands for fault-injection tests
"""

from __future__ import annotations

import os
import subprocess
import sys
import time
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Iterable, Optional

import httpx


# Paths / directories
ROOT_DIR = Path(__file__).resolve().parents[2]
TESTS_OUTPUT_DIR = ROOT_DIR / "tests_output"
TESTS_OUTPUT_DIR.mkdir(parents=True, exist_ok=True)


def _env_url(name: str, default: str) -> str:
    return os.getenv(name, default).rstrip("/")


# Base URLs (can be overridden from environment)
USERS_URL = _env_url("USERS_URL", "http://localhost:8001")
ORDERS_URL = _env_url("ORDERS_URL", "http://localhost:8002")
PAYMENTS_URL = _env_url("PAYMENTS_URL", "http://localhost:8003")
ANALYTICS_URL = _env_url("ANALYTICS_URL", "http://localhost:8004")
PROMETHEUS_URL = _env_url("PROMETHEUS_URL", "http://localhost:9090")
RABBITMQ_MANAGEMENT_URL = _env_url("RABBITMQ_MANAGEMENT_URL", "http://localhost:15672")


def get_log_path(filename: str) -> Path:
    """
    Return full path for a log file under tests_output/.
    """
    return TESTS_OUTPUT_DIR / filename


def _ts() -> str:
    return datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S")


def log_line(
    test_name: str,
    step: str,
    status: str,
    details: str = "",
    log_file: Optional[Path] = None,
) -> None:
    """
    Write a single log line both to stdout and (optionally) to a log file.

    Format:
    timestamp | TEST | STEP | STATUS | details
    """
    line = f"{_ts()} | {test_name} | {step} | {status} | {details}"
    print(line)
    if log_file is not None:
        log_file.parent.mkdir(parents=True, exist_ok=True)
        with log_file.open("a", encoding="utf-8") as f:
            f.write(line + "\n")


def assert_result(
    test_name: str,
    condition: bool,
    step: str,
    details: str,
    log_file: Optional[Path],
) -> bool:
    """
    Helper to assert a test condition and log PASS / FAIL for the step.
    Returns the condition unchanged so it can be chained.
    """
    status = "PASS" if condition else "FAIL"
    log_line(test_name, step, status, details, log_file)
    return condition


def finalize_test(test_name: str, success: bool, log_file: Path) -> None:
    """
    Log final PASS / FAIL line and set process exit code accordingly.
    """
    status = "PASS" if success else "FAIL"
    log_line(test_name, "RESULT", status, "", log_file)
    # For orchestration by run_all_tests.py
    if not success:
        sys.exit(1)


@dataclass
class AuthContext:
    email: str
    password: str
    token: str


def ensure_user_and_login(
    email: str,
    password: str,
    client: httpx.Client,
    test_name: str,
    log_file: Path,
) -> AuthContext:
    """
    Register user if needed and obtain JWT token via /users/login.
    """
    # Try to register
    register_url = f"{USERS_URL}/users/register"
    login_url = f"{USERS_URL}/users/login"

    log_line(test_name, "register", "INFO", f"POST {register_url}", log_file)
    resp = client.post(register_url, json={"email": email, "password": password})
    if resp.status_code == 400:
        # Treat "Email already registered" as normal case
        try:
            body = resp.json()
        except Exception:
            body = {}
        if body.get("detail") == "Email already registered":
            log_line(
                test_name,
                "register",
                "INFO",
                "User already registered, continuing",
                log_file,
            )
        else:
            assert_result(
                test_name,
                False,
                "register",
                f"Unexpected 400 response: {body}",
                log_file,
            )
            sys.exit(1)
    elif resp.is_success:
        log_line(test_name, "register", "PASS", "User registered", log_file)
    else:
        assert_result(
            test_name,
            False,
            "register",
            f"Unexpected status {resp.status_code}: {resp.text}",
            log_file,
        )
        sys.exit(1)

    # Login
    log_line(test_name, "login", "INFO", f"POST {login_url}", log_file)
    resp = client.post(login_url, json={"email": email, "password": password})
    if not resp.is_success:
        assert_result(
            test_name,
            False,
            "login",
            f"Login failed: {resp.status_code} {resp.text}",
            log_file,
        )
        sys.exit(1)
    token = resp.json().get("access_token")
    if not token:
        assert_result(
            test_name,
            False,
            "login",
            "No access_token in response",
            log_file,
        )
        sys.exit(1)
    log_line(test_name, "login", "PASS", "Got JWT token", log_file)
    return AuthContext(email=email, password=password, token=token)


def wait_for_order_status(
    order_id: str,
    token: str,
    expected_statuses: Iterable[str],
    timeout_seconds: float,
    poll_interval: float,
    test_name: str,
    log_file: Path,
) -> Optional[str]:
    """
    Poll GET /orders/{id} until status in expected_statuses or timeout.
    Returns final status or None if timeout.
    """
    url = f"{ORDERS_URL}/orders/{order_id}"
    headers = {"Authorization": f"Bearer {token}"}
    deadline = time.time() + timeout_seconds
    expected_set = {s.lower() for s in expected_statuses}

    while time.time() < deadline:
        # trust_env=False выключает системные прокси, чтобы локальные
        # запросы на http://localhost:8002 не шли через корпоративный прокси
        resp = httpx.get(url, headers=headers, timeout=5.0, trust_env=False)
        if not resp.is_success:
            log_line(
                test_name,
                "wait_order",
                "INFO",
                f"Status poll got {resp.status_code}: {resp.text}",
                log_file,
            )
        else:
            data = resp.json()
            status = str(data.get("status", "")).lower()
            log_line(
                test_name,
                "wait_order",
                "INFO",
                f"Current status={status}",
                log_file,
            )
            if status in expected_set:
                return status
        time.sleep(poll_interval)

    log_line(
        test_name,
        "wait_order",
        "FAIL",
        f"Timeout waiting for statuses {expected_set}",
        log_file,
    )
    return None


def docker_container_name(service: str, default_project: str = "petro") -> str:
    """
    Build container name like '<project>-<service>-1' using COMPOSE_PROJECT_NAME if set.
    """
    project = os.getenv("COMPOSE_PROJECT_NAME", default_project)
    return f"{project}-{service}-1"


def run_docker_command(
    args: list[str],
    test_name: str,
    log_file: Path,
    check: bool = False,
) -> subprocess.CompletedProcess:
    """
    Run a docker CLI command (e.g., ['stop', 'petro-analytics-1']).
    Logs command, return code, stdout/stderr.
    """
    cmd = ["docker"] + args
    log_line(test_name, "docker", "INFO", f"Running command: {' '.join(cmd)}", log_file)
    result = subprocess.run(
        cmd,
        cwd=ROOT_DIR,
        capture_output=True,
        text=True,
    )
    details = f"rc={result.returncode}, stdout={result.stdout.strip()}, stderr={result.stderr.strip()}"
    log_line(test_name, "docker", "INFO", details, log_file)
    if check and result.returncode != 0:
        log_line(
            test_name,
            "docker",
            "FAIL",
            f"Command failed with rc={result.returncode}",
            log_file,
        )
    return result


def docker_compose(
    args: list[str],
    test_name: str = "docker_compose",
    log_file: Optional[Path] = None,
    check: bool = False,
) -> subprocess.CompletedProcess:
    """
    Run Docker Compose v2 from the project root.
    """
    target_log = log_file or get_log_path("docker_compose.log")
    cmd = ["docker", "compose"] + args
    log_line(test_name, "docker_compose", "INFO", f"Running command: {' '.join(cmd)}", target_log)
    result = subprocess.run(
        cmd,
        cwd=ROOT_DIR,
        capture_output=True,
        text=True,
    )
    combined_output = f"{result.stdout}\n{result.stderr}".lower()
    if result.returncode != 0 and "unknown command" in combined_output:
        cmd = ["docker-compose"] + args
        log_line(test_name, "docker_compose", "INFO", f"Retrying command: {' '.join(cmd)}", target_log)
        result = subprocess.run(
            cmd,
            cwd=ROOT_DIR,
            capture_output=True,
            text=True,
        )
    details = f"rc={result.returncode}, stdout={result.stdout.strip()}, stderr={result.stderr.strip()}"
    log_line(test_name, "docker_compose", "INFO", details, target_log)
    if check and result.returncode != 0:
        log_line(test_name, "docker_compose", "FAIL", f"Command failed with rc={result.returncode}", target_log)
    return result

