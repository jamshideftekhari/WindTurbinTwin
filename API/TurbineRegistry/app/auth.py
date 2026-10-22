# app/auth.py — JWT creation, verification, and FastAPI dependency
#
# Uses only stdlib + PyJWT — no Rust/Cargo dependencies.
#
#   Password hashing : stdlib hashlib.pbkdf2_hmac  (PBKDF2-HMAC-SHA256,
#                      260 000 iterations — OWASP 2023 minimum)
#   JWT              : PyJWT  (pure Python, no cryptography / bcrypt needed)
#
# MVP user store: three seed users (admin / operator / field_tech) hashed at
# startup from environment variables.  Replace with a users DB table and
# Keycloak integration for production.

from __future__ import annotations

import base64
import hashlib
import logging
import os
import secrets
from datetime import datetime, timedelta, timezone
from typing import Optional

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.config import get_settings
from app.schemas import CurrentUser

logger = logging.getLogger(__name__)
settings = get_settings()

# ── Password hashing (PBKDF2-HMAC-SHA256) ────────────────────────────────────
# stdlib only — no bcrypt, no Cargo, no Rust.

_PBKDF2_ITERATIONS = 260_000
_PBKDF2_HASH       = "sha256"
_SALT_BYTES        = 16


def hash_password(plain: str) -> str:
    """Return a base64-encoded salt+digest string."""
    salt   = os.urandom(_SALT_BYTES)
    digest = hashlib.pbkdf2_hmac(_PBKDF2_HASH, plain.encode(), salt, _PBKDF2_ITERATIONS)
    return base64.b64encode(salt + digest).decode()


def verify_password(plain: str, stored: str) -> bool:
    """Constant-time verification against a hash produced by hash_password()."""
    raw    = base64.b64decode(stored.encode())
    salt   = raw[:_SALT_BYTES]
    stored_digest = raw[_SALT_BYTES:]
    digest = hashlib.pbkdf2_hmac(_PBKDF2_HASH, plain.encode(), salt, _PBKDF2_ITERATIONS)
    return secrets.compare_digest(digest, stored_digest)


# ── Seed user store ───────────────────────────────────────────────────────────
# Hashed once at import time.

def _build_user_store() -> dict[str, dict]:
    seed = [
        {"username": "admin",      "password": settings.admin_password,      "role": "admin"},
        {"username": "operator",   "password": settings.operator_password,   "role": "operator"},
        {"username": "field_tech", "password": settings.field_tech_password, "role": "field_tech"},
    ]
    return {
        u["username"]: {
            "username":        u["username"],
            "hashed_password": hash_password(u["password"]),
            "role":            u["role"],
        }
        for u in seed
    }


_USER_STORE: dict[str, dict] = _build_user_store()


# ── Token operations ──────────────────────────────────────────────────────────

def create_access_token(
    data: dict, expires_delta: Optional[timedelta] = None
) -> str:
    payload = data.copy()
    payload["exp"] = datetime.now(timezone.utc) + (
        expires_delta or timedelta(minutes=settings.jwt_expire_minutes)
    )
    return jwt.encode(payload, settings.jwt_secret_key, algorithm=settings.jwt_algorithm)


def authenticate_user(username: str, password: str) -> Optional[dict]:
    user = _USER_STORE.get(username)
    if not user:
        return None
    if not verify_password(password, user["hashed_password"]):
        return None
    return user


# ── FastAPI dependency ────────────────────────────────────────────────────────

_bearer = HTTPBearer()


async def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(_bearer),
) -> CurrentUser:
    """
    Validate the Bearer JWT and return the current user.
    Raises HTTP 401 if the token is missing, expired, or tampered with.
    """
    exc = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        payload = jwt.decode(
            credentials.credentials,
            settings.jwt_secret_key,
            algorithms=[settings.jwt_algorithm],
        )
        username: str = payload.get("sub")  # type: ignore[assignment]
        if username is None:
            raise exc
    except jwt.InvalidTokenError:
        raise exc

    return CurrentUser(username=username, role=payload.get("role", "viewer"))


def require_role(*roles: str):
    """
    Dependency factory — gate an endpoint to one or more roles.

    Usage:
        @router.post("/turbines", dependencies=[Depends(require_role("admin"))])
    """
    async def _check(user: CurrentUser = Depends(get_current_user)) -> CurrentUser:
        if user.role not in roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Role '{user.role}' is not permitted. Required: {list(roles)}",
            )
        return user

    return _check
