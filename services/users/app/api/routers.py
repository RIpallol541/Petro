"""Users API routes."""
from fastapi import APIRouter, Depends, HTTPException, status, Request
from pydantic import BaseModel, EmailStr
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
import time

from app.api.deps import get_current_user_id
from app.core.security import get_password_hash, create_access_token, verify_password
from app.db.models import User
from app.db.session import get_db
from app.core.metrics import http_requests_total, http_request_duration, errors_total, db_errors_total

router = APIRouter(prefix="/users", tags=["users"])


class RegisterRequest(BaseModel):
    email: EmailStr
    password: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


class UserResponse(BaseModel):
    id: str
    email: str

    class Config:
        from_attributes = True


def _record_request(request: Request, path: str, status_code: int, duration: float):
    http_requests_total.labels(method=request.method, path=path, status=status_code).inc()
    http_request_duration.labels(method=request.method, path=path).observe(duration)


@router.post("/register", response_model=UserResponse)
async def register(
    body: RegisterRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    start = time.perf_counter()
    path = "/users/register"
    try:
        result = await db.execute(select(User).where(User.email == body.email))
        if result.scalar_one_or_none():
            _record_request(request, path, 400, time.perf_counter() - start)
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Email already registered")
        user = User(email=body.email, hashed_password=get_password_hash(body.password))
        db.add(user)
        await db.flush()
        await db.refresh(user)
        _record_request(request, path, 200, time.perf_counter() - start)
        return UserResponse(id=user.id, email=user.email)
    except HTTPException:
        raise
    except Exception as e:
        db_errors_total.inc()
        errors_total.labels(type="register").inc()
        _record_request(request, path, 500, time.perf_counter() - start)
        raise HTTPException(status_code=500, detail="Registration failed") from e


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


@router.post("/login", response_model=TokenResponse)
async def login(
    body: LoginRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    start = time.perf_counter()
    path = "/users/login"
    try:
        result = await db.execute(select(User).where(User.email == body.email))
        user = result.scalar_one_or_none()
        if not user or not verify_password(body.password, user.hashed_password):
            _record_request(request, path, 401, time.perf_counter() - start)
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid credentials")
        token = create_access_token(data={"sub": user.id})
        _record_request(request, path, 200, time.perf_counter() - start)
        return TokenResponse(access_token=token)
    except HTTPException:
        raise
    except Exception as e:
        db_errors_total.inc()
        errors_total.labels(type="login").inc()
        _record_request(request, path, 500, time.perf_counter() - start)
        raise HTTPException(status_code=500, detail="Login failed") from e


@router.get("/me", response_model=UserResponse)
async def me(
    request: Request,
    user_id: str = Depends(get_current_user_id),
    db: AsyncSession = Depends(get_db),
):
    start = time.perf_counter()
    path = "/users/me"
    try:
        result = await db.execute(select(User).where(User.id == user_id))
        user = result.scalar_one_or_none()
        if not user:
            _record_request(request, path, 404, time.perf_counter() - start)
            raise HTTPException(status_code=404, detail="User not found")
        _record_request(request, path, 200, time.perf_counter() - start)
        return UserResponse(id=user.id, email=user.email)
    except HTTPException:
        raise
    except Exception as e:
        db_errors_total.inc()
        errors_total.labels(type="me").inc()
        _record_request(request, path, 500, time.perf_counter() - start)
        raise HTTPException(status_code=500, detail="Failed") from e
