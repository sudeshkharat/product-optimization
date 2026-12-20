"""
JWT authentication + daily usage limit enforcement.

SSE note: browsers cannot send custom headers via EventSource, so SSE stream
endpoints accept the token as ?token=<jwt> query parameter instead of the
Authorization header. get_current_user_sse() handles both.
"""

from datetime import datetime, timedelta

from fastapi import Depends, Header, Query, HTTPException
from jose import JWTError, jwt
from passlib.context import CryptContext

from .config import JWT_SECRET
from .database import get_daily_usage, get_user_by_id, increment_usage

ALGORITHM         = "HS256"
TOKEN_EXPIRE_DAYS = 7
DAILY_LIMIT       = 3

_pwd = CryptContext(schemes=["bcrypt"], deprecated="auto")


# ── Password helpers ──────────────────────────────────────────────────────────

def hash_password(plain: str) -> str:
    return _pwd.hash(plain)


def verify_password(plain: str, hashed: str) -> bool:
    return _pwd.verify(plain, hashed)


# ── JWT helpers ───────────────────────────────────────────────────────────────

def create_token(user_id: int) -> str:
    expire  = datetime.utcnow() + timedelta(days=TOKEN_EXPIRE_DAYS)
    payload = {"sub": str(user_id), "exp": expire}
    return jwt.encode(payload, JWT_SECRET, algorithm=ALGORITHM)


def _decode_token(token: str) -> int:
    try:
        payload = jwt.decode(token, JWT_SECRET, algorithms=[ALGORITHM])
        return int(payload["sub"])
    except JWTError:
        raise HTTPException(status_code=401, detail="Invalid or expired token.")


def _resolve_user(raw_token: str | None) -> dict:
    if not raw_token:
        raise HTTPException(status_code=401, detail="Not authenticated.")
    user_id = _decode_token(raw_token)
    user    = get_user_by_id(user_id)
    if not user:
        raise HTTPException(status_code=401, detail="User not found.")
    return user


# ── FastAPI dependencies ──────────────────────────────────────────────────────

def get_current_user(authorization: str = Header(default=None)) -> dict:
    """Standard auth — reads Bearer token from Authorization header."""
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Not authenticated.")
    return _resolve_user(authorization.split(" ", 1)[1])


def get_current_user_sse(
    authorization: str = Header(default=None),
    token: str         = Query(default=None),
) -> dict:
    """
    SSE auth — accepts token from either:
      • Authorization: Bearer <token>   (fetch / XHR)
      • ?token=<jwt>                    (EventSource, which can't set headers)
    """
    raw = token
    if not raw and authorization and authorization.startswith("Bearer "):
        raw = authorization.split(" ", 1)[1]
    return _resolve_user(raw)


def require_usage_quota(user: dict = Depends(get_current_user)) -> dict:
    """
    Enforce daily limit before starting an optimization.
    Admin users (is_admin=1) are always allowed through with no limit.
    """
    if user.get("is_admin"):
        return user                          # unlimited for admin
    usage = get_daily_usage(user["id"])
    if usage >= DAILY_LIMIT:
        raise HTTPException(
            status_code=429,
            detail=f"Daily limit reached ({DAILY_LIMIT} optimizations/day). Resets at midnight UTC.",
        )
    return user
