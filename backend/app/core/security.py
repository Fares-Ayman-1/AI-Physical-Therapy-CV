"""Passwords (argon2id), access tokens (short JWTs) and one-time tokens (random, stored only as a SHA-256 hash)."""
import datetime as dt
import hashlib
import secrets
import uuid

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError

from app.core.config import settings

_hasher = PasswordHasher()  # argon2id with the library's recommended cost
ALGORITHM = "HS256"
ISSUER = "ai-physical-therapy"

# A short block-list of the most common passwords; the full breached-password check is in TODO-PRODUCTION.md.
COMMON_PASSWORDS = {
    "password", "password1", "12345678", "123456789", "1234567890", "qwerty123", "qwertyuiop", "11111111",
    "00000000", "iloveyou", "abc12345", "password123", "admin123", "welcome1", "letmein1", "football",
    "baseball", "sunshine", "princess", "12341234", "87654321", "passw0rd", "aa123456", "asdfghjk",
}


def hash_password(password: str) -> str:
    return _hasher.hash(password)


def verify_password(password_hash: str | None, password: str) -> bool:
    if not password_hash:
        _hasher.hash(password)  # same work as a real check, so timing does not reveal missing accounts
        return False
    try:
        return _hasher.verify(password_hash, password)
    except (VerificationError, InvalidHashError):
        return False


def password_problem(password: str) -> str | None:
    """None when the password is acceptable, else the reason (NIST: length and block-list, no composition rules)."""
    if len(password) < 8:
        return "The password must have at least 8 characters."
    if len(password) > 128:
        return "The password must have at most 128 characters."
    if password.lower() in COMMON_PASSWORDS:
        return "This password is too common. Please choose another one."
    return None


def make_access_token(user_id: uuid.UUID, role: str) -> tuple[str, int]:
    """A signed JWT for API calls. Returns the token and its lifetime in seconds."""
    now = dt.datetime.now(dt.UTC)
    ttl = dt.timedelta(minutes=settings.access_token_minutes)
    payload = {"sub": str(user_id), "role": role, "type": "access", "iss": ISSUER,
               "iat": now, "exp": now + ttl, "jti": uuid.uuid4().hex}
    return jwt.encode(payload, settings.jwt_secret, algorithm=ALGORITHM), int(ttl.total_seconds())


def decode_access_token(token: str) -> dict:
    payload = jwt.decode(token, settings.jwt_secret, algorithms=[ALGORITHM], issuer=ISSUER,
                         options={"require": ["exp", "sub", "iss"]})
    if payload.get("type") != "access":
        raise jwt.InvalidTokenError("not an access token")
    return payload


def new_token() -> str:
    """A random token for e-mail links and refresh cookies (about 64 characters, URL-safe)."""
    return secrets.token_urlsafe(48)


def token_hash(raw: str) -> str:
    return hashlib.sha256(raw.encode()).hexdigest()
