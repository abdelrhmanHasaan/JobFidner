"""Auth endpoint tests — registration, login, profile, token refresh."""

from __future__ import annotations

import pytest


@pytest.mark.asyncio
async def test_register_success(client):
    """New user registration returns tokens."""
    resp = await client.post("/api/auth/register", json={
        "email": "new@example.com",
        "password": "securepass123",
        "consent_llm_processing": True,
    })
    assert resp.status_code == 201
    data = resp.json()
    assert "access_token" in data
    assert "refresh_token" in data
    assert data["token_type"] == "bearer"


@pytest.mark.asyncio
async def test_register_duplicate_email(client, test_user):
    """Registering with an existing email returns 409."""
    resp = await client.post("/api/auth/register", json={
        "email": "test@example.com",
        "password": "anotherpass123",
    })
    assert resp.status_code == 409
    assert resp.json()["detail"]["code"] == "AUTH_EMAIL_EXISTS"


@pytest.mark.asyncio
async def test_register_weak_password(client):
    """Password shorter than 8 chars is rejected."""
    resp = await client.post("/api/auth/register", json={
        "email": "weak@example.com",
        "password": "short",
    })
    assert resp.status_code == 422


@pytest.mark.asyncio
async def test_login_success(client, test_user):
    """Valid credentials return tokens."""
    resp = await client.post("/api/auth/login", json={
        "email": "test@example.com",
        "password": "testpassword123",
    })
    assert resp.status_code == 200
    assert "access_token" in resp.json()


@pytest.mark.asyncio
async def test_login_wrong_password(client, test_user):
    """Wrong password returns 401."""
    resp = await client.post("/api/auth/login", json={
        "email": "test@example.com",
        "password": "wrongpassword",
    })
    assert resp.status_code == 401
    assert resp.json()["detail"]["code"] == "AUTH_INVALID_CREDENTIALS"


@pytest.mark.asyncio
async def test_login_nonexistent_user(client):
    """Login with non-existent email returns 401."""
    resp = await client.post("/api/auth/login", json={
        "email": "nobody@example.com",
        "password": "whatever123",
    })
    assert resp.status_code == 401


@pytest.mark.asyncio
async def test_get_profile(client, auth_headers):
    """Authenticated user can fetch their profile."""
    resp = await client.get("/api/auth/me", headers=auth_headers)
    assert resp.status_code == 200
    assert resp.json()["email"] == "test@example.com"


@pytest.mark.asyncio
async def test_get_profile_no_auth(client):
    """Unauthenticated request to /me returns 401."""
    resp = await client.get("/api/auth/me")
    assert resp.status_code == 401


@pytest.mark.asyncio
async def test_get_profile_bad_token(client):
    """Invalid token returns 401."""
    resp = await client.get(
        "/api/auth/me",
        headers={"Authorization": "Bearer invalid.token.here"},
    )
    assert resp.status_code == 401


@pytest.mark.asyncio
async def test_data_export(client, auth_headers):
    """GDPR data export returns user data structure."""
    resp = await client.get("/api/auth/me/data-export", headers=auth_headers)
    assert resp.status_code == 200
    data = resp.json()
    assert "user" in data
    assert "cvs" in data
    assert "job_searches" in data


@pytest.mark.asyncio
async def test_delete_account(client, auth_headers):
    """GDPR deletion returns 204 and deletes the user."""
    resp = await client.delete("/api/auth/me", headers=auth_headers)
    assert resp.status_code == 204

    # Verify user is gone
    resp2 = await client.get("/api/auth/me", headers=auth_headers)
    assert resp2.status_code == 401
