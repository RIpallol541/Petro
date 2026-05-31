"""
Configuration values for test scripts.

Can be overridden via environment variables where appropriate.
"""

from __future__ import annotations

import os


REQUEST_TIMEOUT = float(os.getenv("TEST_REQUEST_TIMEOUT", "5.0"))

# How long to wait for async order status propagation (seconds)
ORDER_WAIT_TIMEOUT = float(os.getenv("TEST_ORDER_WAIT_TIMEOUT", "60.0"))
ORDER_POLL_INTERVAL = float(os.getenv("TEST_ORDER_POLL_INTERVAL", "2.0"))

# Parallel orders configuration
PARALLEL_ORDERS = int(os.getenv("TEST_PARALLEL_ORDERS", "20"))

# E2E user credentials
TEST_USER_EMAIL = os.getenv("TEST_USER_EMAIL", "e2e@test.com")
TEST_USER_PASSWORD = os.getenv("TEST_USER_PASSWORD", "secret123")

# Docker / compose
DOCKER_PROJECT_NAME = os.getenv("COMPOSE_PROJECT_NAME", "petro")

# RabbitMQ credentials for management API
RABBITMQ_USER = os.getenv("RABBITMQ_USER", "guest")
RABBITMQ_PASSWORD = os.getenv("RABBITMQ_PASSWORD", "guest")

# Prometheus API
PROMETHEUS_QUERY_TIMEOUT = float(os.getenv("PROMETHEUS_QUERY_TIMEOUT", "5.0"))

