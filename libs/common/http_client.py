"""HTTP client with timeout, retry (tenacity) and circuit breaker (pybreaker)."""
from typing import Callable, TypeVar, Awaitable

import httpx
from pybreaker import CircuitBreaker, CircuitBreakerError

T = TypeVar("T")

DEFAULT_TIMEOUT = 3.0
DEFAULT_RETRY_ATTEMPTS = 5
DEFAULT_RETRY_MIN_WAIT = 0.5
DEFAULT_RETRY_MAX_WAIT = 4.0


def create_http_client(
    timeout: float = DEFAULT_TIMEOUT,
    request_id_header: str | None = None,
) -> httpx.AsyncClient:
    """Create AsyncClient with timeout."""
    return httpx.AsyncClient(
        timeout=httpx.Timeout(timeout),
        headers={"X-Request-ID": request_id_header} if request_id_header else {},
    )


def with_retry_async(
    attempts: int = DEFAULT_RETRY_ATTEMPTS,
    min_wait: float = DEFAULT_RETRY_MIN_WAIT,
    max_wait: float = DEFAULT_RETRY_MAX_WAIT,
):
    """Decorator: retry async on transport/connection errors with exponential backoff."""
    from tenacity import (
        retry,
        stop_after_attempt,
        wait_exponential,
        retry_if_exception_type,
    )
    return retry(
        stop=stop_after_attempt(attempts),
        wait=wait_exponential(multiplier=1, min=min_wait, max=max_wait),
        retry=retry_if_exception_type((httpx.ConnectError, httpx.TimeoutException)),
        reraise=True,
    )


def create_circuit_breaker(name: str = "default", fail_max: int = 5):
    """Create a circuit breaker instance."""
    return CircuitBreaker(fail_max=fail_max, name=name)


async def call_with_circuit_breaker(
    cb: CircuitBreaker,
    coro_factory: Callable[[], Awaitable[T]],
) -> T:
    """Run async call under pybreaker circuit breaker using its native API."""
    # Используем публичный метод pybreaker, чтобы не опираться на внутренние атрибуты
    if hasattr(cb, "call_async"):
        # pybreaker >= 1.0: есть нативная поддержка async
        return await cb.call_async(coro_factory)
    # Fallback: синхронный вызов, оборачивающий корутину
    def _wrapper() -> T:
        # NOTE: в этом fallback исключения внутри корутины могут не учитываться брейкером корректно,
        # но он будет использоваться только если нет call_async.
        import asyncio
        return asyncio.get_event_loop().run_until_complete(coro_factory())
    return cb.call(_wrapper)


class PaymentsHttpClient:
    """Async HTTP client for Orders->Payments with circuit breaker and request_id."""

    def __init__(
        self,
        base_url: str,
        circuit_breaker: CircuitBreaker,
        client: httpx.AsyncClient,
        get_request_id: Callable[[], str],
    ):
        self.base_url = base_url.rstrip("/")
        self.cb = circuit_breaker
        self._client = client
        self._get_request_id = get_request_id

    def _headers(self) -> dict:
        return {"X-Request-ID": self._get_request_id()}

    async def post_payment(self, payload: dict) -> httpx.Response:
        return await call_with_circuit_breaker(
            self.cb,
            lambda: self._client.post(
                f"{self.base_url}/payments",
                json=payload,
                headers=self._headers(),
            ),
        )

    async def get_payment(self, payment_id: str) -> httpx.Response:
        return await call_with_circuit_breaker(
            self.cb,
            lambda: self._client.get(
                f"{self.base_url}/payments/{payment_id}",
                headers=self._headers(),
            ),
        )
