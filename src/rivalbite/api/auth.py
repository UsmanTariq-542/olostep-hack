import re

import psycopg
from fastapi import APIRouter, Depends, HTTPException

from rivalbite.api.deps import current_owner_id, get_db, get_settings
from rivalbite.auth.security import create_token, hash_password, verify_password
from rivalbite.config import Settings
from rivalbite.models import Credentials, TokenResponse

router = APIRouter()
_EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def _clean_email(email: str) -> str:
    email = email.strip().lower()
    if not _EMAIL.match(email):
        raise HTTPException(422, "Enter a valid email address")
    return email


@router.post("/auth/signup", response_model=TokenResponse)
def signup(body: Credentials, conn: psycopg.Connection = Depends(get_db), settings: Settings = Depends(get_settings)):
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
    row = conn.execute("SELECT id, password_hash FROM owners WHERE email = %s", (body.email.strip().lower(),)).fetchone()
    if row is None or not verify_password(body.password, row[1]):
        raise HTTPException(401, "Email or password is incorrect")
    return TokenResponse(access_token=create_token(row[0], settings.jwt_secret, settings.token_hours))


@router.get("/me")
def me(owner_id: int = Depends(current_owner_id), conn: psycopg.Connection = Depends(get_db)):
    row = conn.execute("SELECT id, email FROM owners WHERE id = %s", (owner_id,)).fetchone()
    return {"id": row[0], "email": row[1]}
