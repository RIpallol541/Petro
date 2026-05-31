"""Request ID middleware - generate and propagate X-Request-ID."""
import uuid
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request


def get_request_id(request: Request) -> str:
    """Get or create request ID from header."""
    return request.headers.get("X-Request-ID") or str(uuid.uuid4())


class RequestIdMiddleware(BaseHTTPMiddleware):
    """Add X-Request-ID to request state and response headers."""

    async def dispatch(self, request: Request, call_next):
        request_id = get_request_id(request)
        request.state.request_id = request_id
        response = await call_next(request)
        response.headers["X-Request-ID"] = request_id
        return response
