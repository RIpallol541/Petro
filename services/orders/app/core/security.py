"""JWT decode only (shared secret with Users)."""
from typing import Any
from jose import JWTError, jwt
from app.core.settings import settings


def decode_token(token: str) -> dict[str, Any] | None:
    try:
        return jwt.decode(token, settings.secret_key, algorithms=[settings.algorithm])
    except JWTError:
        return None
