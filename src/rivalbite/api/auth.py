import re

import psycopg
from fastapi import APIRouter, Depends, HTTPException

from rivalbite.api.deps import current_owner_id, get_db, get_settings, require_safe_secret
from rivalbite.auth.security import create_token, hash_password, verify_password
from rivalbite.config import Settings
from rivalbite.models import Credentials, TokenResponse

router = APIRouter()
_EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


_DUMMY_HASH = hash_password("not-a-real-password")


def _check_password_length(password: str) -> None:
    if len(password) > 128:
        raise HTTPException(422, "Password is too long (maximum 128 characters)")


def _clean_email(email: str) -> str:
    email = email.strip().lower()
    if not _EMAIL.match(email):
        raise HTTPException(422, "Enter a valid email address")
    return email


@router.post("/auth/signup", response_model=TokenResponse)
def signup(body: Credentials, conn: psycopg.Connection = Depends(get_db), settings: Settings = Depends(get_settings)):
    require_safe_secret(settings)
    _check_password_length(body.password)
    email = _clean_email(body.email)
    try:
        owner_id = conn.execute(
            "INSERT INTO owners (email, password_hash) VALUES (%s, %s) RETURNING id",
            (email, hash_password(body.password)),
        ).fetchone()[0]
    except psycopg.errors.UniqueViolation:
        raise HTTPException(409, "An account with this email already exists") from None
    return TokenResponse(access_token=create_token(owner_id, settings.jwt_secret, settings.token_hours))


@router.post("/auth/login", response_model=TokenResponse)
def login(body: Credentials, conn: psycopg.Connection = Depends(get_db), settings: Settings = Depends(get_settings)):
    require_safe_secret(settings)
    _check_password_length(body.password)
    row = conn.execute("SELECT id, password_hash FROM owners WHERE email = %s", (body.email.strip().lower(),)).fetchone()
    if row is None:
        verify_password(body.password, _DUMMY_HASH)  # same work as a real login, so timing does not reveal who has an account
    if row is None or not verify_password(body.password, row[1]):
        raise HTTPException(401, "Email or password is incorrect")
    return TokenResponse(access_token=create_token(row[0], settings.jwt_secret, settings.token_hours))


@router.get("/me")
def me(owner_id: int = Depends(current_owner_id), conn: psycopg.Connection = Depends(get_db)):
    row = conn.execute("SELECT id, email FROM owners WHERE id = %s", (owner_id,)).fetchone()
    return {"id": row[0], "email": row[1]}
