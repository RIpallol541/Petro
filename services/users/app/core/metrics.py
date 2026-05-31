"""Prometheus metrics for users service."""
from libs.common.metrics import (
    get_http_requests_total,
    get_http_request_duration_seconds,
    get_errors_total,
    get_db_errors_total,
)

SERVICE_NAME = "users"
http_requests_total = get_http_requests_total(SERVICE_NAME)
http_request_duration = get_http_request_duration_seconds(SERVICE_NAME)
errors_total = get_errors_total(SERVICE_NAME)
db_errors_total = get_db_errors_total(SERVICE_NAME)
