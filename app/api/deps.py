"""Shared FastAPI dependencies: DB session, auth, rate limiting."""
from fastapi import Depends, Header, Request
from sqlalchemy.orm import Session

from app.config import settings
from app.core.exceptions import AppError
from app.core.security import rate_limiter
from app.db.session import get_db


def enforce_rate_limit(request: Request):
    client_key = request.client.host if request.client else "unknown"
    rate_limiter.check(client_key)


def get_current_user(authorization: str | None = Header(default=None)):
    """
    Optional JWT auth (Requirement #17 - "Authentication (optional)").
    Disabled by default via AUTH_ENABLED=false so the API is usable out of
    the box; flip it on and front the API with real user/API-key issuance
    for production multi-tenant use.
    """
    if not settings.AUTH_ENABLED:
        return {"sub": "anonymous"}
    if not authorization or not authorization.startswith("Bearer "):
        raise AppError("Missing or invalid Authorization header", details={})
    token = authorization.split(" ", 1)[1]
    from jose import JWTError, jwt

    try:
        payload = jwt.decode(token, settings.JWT_SECRET, algorithms=[settings.JWT_ALGORITHM])
        return payload
    except JWTError as e:
        raise AppError(f"Invalid token: {e}")
