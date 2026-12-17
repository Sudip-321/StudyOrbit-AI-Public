"""
FastAPI Dependencies for StudyOrbit AI.
Provides database sessions, JWT authentication, role-based access control,
and rate-limiting protection.
"""

import threading
import time
from collections import defaultdict
from typing import Callable, List, Optional
from fastapi import Depends, Header, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.exceptions import AppException
from app.core.security import decode_access_token
from app.db.session import get_db
from app.models.user import User

settings = get_settings()
bearer_scheme = HTTPBearer(auto_error=False)

# Thread-safe in-memory sliding-window rate limiter.
# NOTE (Deployment Scope): Enforces limits accurately per Python worker process
# for single-process deployments. Multi-worker or multi-replica cloud deployments
# must back this limiter with a shared store such as Redis for global enforcement.
_rate_limit_lock = threading.Lock()
_rate_limits: defaultdict = defaultdict(list)


def reset_rate_limits() -> None:
    """Clears rate limit counters (used by test fixtures and maintenance)."""
    with _rate_limit_lock:
        _rate_limits.clear()


def _resolve_rate_limit_identity(request: Request, key_scope: str) -> str:
    client_ip = request.client.host if request.client else "127.0.0.1"
    if key_scope == "ip":
        return f"ip:{client_ip}"

    auth_header = request.headers.get("authorization") or ""
    if auth_header.lower().startswith("bearer "):
        token = auth_header[7:].strip()
        payload = decode_access_token(token)
        if payload and payload.get("sub"):
            return f"user:{payload['sub']}"

    return f"ip:{client_ip}"


def check_rate_limit(
    max_requests: int = 15,
    window_seconds: int = 60,
    key_scope: str = "auto",
) -> Callable:
    """
    Returns a dependency enforcing thread-safe sliding-window rate limits.
    - key_scope='ip': strictly keys by client IP (login/registration/password reset).
    - key_scope='auto'|'user': keys by authenticated JWT user ID when present, else IP.
    """
    def dependency(request: Request) -> None:
        if not get_settings().RATE_LIMIT_ENABLED:
            return
        identity = _resolve_rate_limit_identity(request, key_scope)
        endpoint = request.url.path
        key = f"{identity}:{endpoint}"
        now = time.time()

        with _rate_limit_lock:
            recent = [t for t in _rate_limits[key] if now - t < window_seconds]
            if len(recent) >= max_requests:
                _rate_limits[key] = recent
                retry_after = max_retry(int(window_seconds - (now - recent[0])), 1)
                raise AppException(
                    message=f"Rate limit exceeded for this action. Please wait {retry_after} seconds before trying again.",
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    code="RATE_LIMIT_EXCEEDED",
                    details={
                        "retry_after_seconds": retry_after,
                        "limit": max_requests,
                        "window_seconds": window_seconds,
                    },
                    headers={
                        "Retry-After": str(retry_after),
                        "X-RateLimit-Limit": str(max_requests),
                    },
                )
            recent.append(now)
            _rate_limits[key] = recent

    return dependency


def max_retry(val: int, minimum: int = 1) -> int:
    return max(val, minimum)


def get_current_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> User:
    """
    Extracts and validates the JWT Bearer token from the Authorization header.
    Returns the authenticated User model instance.
    """
    if not credentials or not credentials.credentials:
        raise AppException(
            message="Authentication credentials were not provided. Please sign in.",
            status_code=status.HTTP_401_UNAUTHORIZED,
            code="NOT_AUTHENTICATED",
        )

    token = credentials.credentials
    payload = decode_access_token(token)

    if not payload or "sub" not in payload:
        raise AppException(
            message="Invalid, expired, or corrupted authentication token.",
            status_code=status.HTTP_401_UNAUTHORIZED,
            code="INVALID_TOKEN",
        )

    try:
        user_id = int(payload["sub"])
    except (ValueError, TypeError):
        raise AppException(
            message="Malformed token subject identifier.",
            status_code=status.HTTP_401_UNAUTHORIZED,
            code="INVALID_TOKEN",
        )

    user = db.execute(select(User).where(User.id == user_id)).scalar_one_or_none()
    if not user:
        raise AppException(
            message="User associated with this token does not exist.",
            status_code=status.HTTP_401_UNAUTHORIZED,
            code="USER_NOT_FOUND",
        )

    if not user.is_active:
        raise AppException(
            message="Account has been suspended or deactivated.",
            status_code=status.HTTP_403_FORBIDDEN,
            code="ACCOUNT_INACTIVE",
        )

    if settings.EMAIL_VERIFICATION_REQUIRED and not user.is_email_verified:
        raise AppException(
            message="Email address has not been verified. Please verify your email before accessing protected resources.",
            status_code=status.HTTP_403_FORBIDDEN,
            code="EMAIL_NOT_VERIFIED",
            details={"email": user.email, "is_email_verified": False},
        )

    return user


def require_role(allowed_roles: List[str]) -> Callable:
    """
    Role-Based Access Control (RBAC) dependency factory.
    Enforces authorization rules (e.g. ['admin'], ['student', 'admin']).
    """
    def role_checker(current_user: User = Depends(get_current_user)) -> User:
        if current_user.role not in allowed_roles:
            raise AppException(
                message="Access denied. Insufficient administrative privileges.",
                status_code=status.HTTP_403_FORBIDDEN,
                code="FORBIDDEN_ROLE",
                details={"required_roles": allowed_roles, "your_role": current_user.role},
            )
        return current_user

    return role_checker
