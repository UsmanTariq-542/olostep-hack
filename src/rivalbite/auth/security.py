"""Password hashing (argon2) and JWT tokens (HS256)."""
from __future__ import annotations

from datetime import UTC, datetime, timedelta

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError

_hasher = PasswordHasher()


def hash_password(password: str) -> str:
    return _hasher.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    try:
        return _hasher.verify(password_hash, password)
    except VerifyMismatchError:
        return False


def create_token(owner_id: int, secret: str, hours: int = 24, now: datetime | None = None) -> str:
    issued = now or datetime.now(UTC)
    return jwt.encode({"sub": str(owner_id), "iat": issued, "exp": issued + timedelta(hours=hours)}, secret, "HS256")


def decode_token(token: str, secret: str) -> int | None:
    """Owner id from a valid, unexpired token; None otherwise."""
    try:
        return int(jwt.decode(token, secret, algorithms=["HS256"], options={"require": ["exp", "sub"]})["sub"])
    except (jwt.PyJWTError, KeyError, ValueError):
        return None
