"""Security (JWT + password hashing) unit tests."""

from __future__ import annotations

import time
from datetime import datetime, timedelta, timezone

import pytest
from jose import jwt

from app.auth.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
    hash_password,
    verify_password,
)
from app.config import get_settings

settings = get_settings()


# ── Password Hashing ──────────────────────────────────────────────────────

def test_hash_password_returns_string():
    hashed = hash_password("mypassword")
    assert isinstance(hashed, str)
    assert len(hashed) > 0


def test_hash_password_is_not_plaintext():
    plain = "mypassword"
    hashed = hash_password(plain)
    assert hashed != plain


def test_hash_password_two_hashes_differ():
    """bcrypt uses a random salt — same password hashes differently each time."""
    h1 = hash_password("same")
    h2 = hash_password("same")
    assert h1 != h2


def test_verify_password_correct():
    plain = "correcthorsebatterystaple"
    hashed = hash_password(plain)
    assert verify_password(plain, hashed) is True


def test_verify_password_wrong():
    hashed = hash_password("correct")
    assert verify_password("wrong", hashed) is False


def test_verify_password_empty():
    hashed = hash_password("nonempty")
    assert verify_password("", hashed) is False


# ── Access Token ──────────────────────────────────────────────────────────

def test_create_access_token_is_jwt():
    token = create_access_token("user-id-123")
    # Should be a valid JWT string (header.payload.signature)
    parts = token.split(".")
    assert len(parts) == 3


def test_access_token_payload():
    user_id = "test-user-abc"
    token = create_access_token(user_id)
    payload = decode_token(token)
    assert payload["sub"] == user_id
    assert payload["type"] == "access"
    assert "exp" in payload


def test_access_token_expires_in_future():
    token = create_access_token("user-xyz")
    payload = decode_token(token)
    exp = datetime.fromtimestamp(payload["exp"], tz=timezone.utc)
    assert exp > datetime.now(timezone.utc)


# ── Refresh Token ─────────────────────────────────────────────────────────

def test_create_refresh_token_is_jwt():
    token = create_refresh_token("user-id-456")
    parts = token.split(".")
    assert len(parts) == 3


def test_refresh_token_payload():
    user_id = "refresh-user-xyz"
    token = create_refresh_token(user_id)
    payload = decode_token(token)
    assert payload["sub"] == user_id
    assert payload["type"] == "refresh"


def test_refresh_token_longer_expiry_than_access():
    """Refresh token expiry should be substantially longer than access token."""
    access = decode_token(create_access_token("u1"))
    refresh = decode_token(create_refresh_token("u1"))
    assert refresh["exp"] > access["exp"]


# ── Token Decoding ────────────────────────────────────────────────────────

def test_decode_token_invalid_raises():
    from jose import JWTError
    with pytest.raises(Exception):
        decode_token("totally.invalid.token")


def test_decode_token_wrong_secret():
    """Token signed with a different secret should fail validation."""
    from jose import JWTError
    payload = {"sub": "user1", "type": "access",
               "exp": datetime.now(timezone.utc) + timedelta(hours=1)}
    bad_token = jwt.encode(payload, "wrong-secret", algorithm="HS256")
    with pytest.raises(Exception):
        decode_token(bad_token)


def test_decode_token_expired():
    """An already-expired token should raise an exception."""
    from jose import JWTError
    payload = {"sub": "user1", "type": "access",
               "exp": datetime.now(timezone.utc) - timedelta(seconds=1)}
    expired_token = jwt.encode(payload, settings.jwt_secret, algorithm=settings.jwt_algorithm)
    with pytest.raises(Exception):
        decode_token(expired_token)
