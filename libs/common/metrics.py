"""Prometheus metrics helpers - counters and histograms."""
from prometheus_client import Counter, Histogram

# Can be used by any service to register same-named metrics
def get_http_requests_total(service_name: str) -> Counter:
    return Counter(
        "http_requests_total",
        "Total HTTP requests",
        ["method", "path", "status"],
        namespace=service_name.replace("-", "_"),
    )


def get_http_request_duration_seconds(service_name: str) -> Histogram:
    return Histogram(
        "http_request_duration_seconds",
        "HTTP request duration in seconds",
        ["method", "path"],
        namespace=service_name.replace("-", "_"),
        buckets=(0.01, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0),
    )


def get_errors_total(service_name: str) -> Counter:
    return Counter(
        "errors_total",
        "Total errors",
        ["type"],
        namespace=service_name.replace("-", "_"),
    )


def get_db_errors_total(service_name: str) -> Counter:
    return Counter(
        "db_errors_total",
        "Total database errors",
        namespace=service_name.replace("-", "_"),
    )


def get_external_requests_total(service_name: str) -> Counter:
    return Counter(
        "external_requests_total",
        "Total external HTTP requests",
        ["target", "status"],
        namespace=service_name.replace("-", "_"),
    )


def get_circuit_breaker_state(service_name: str) -> Counter:
    return Counter(
        "circuit_breaker_transitions_total",
        "Circuit breaker state transitions",
        ["target", "state"],
        namespace=service_name.replace("-", "_"),
    )
