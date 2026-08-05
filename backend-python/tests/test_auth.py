"""Auth endpoint tests — registration, login, profile, token refresh, GDPR."""

from __future__ import annotations

import pytest

# ── Registration ──────────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_register_success(client):
    """New user registration returns a success message and sets auth cookies."""
    resp = await client.post(
        "/api/auth/register",
        json={
            "email": "new@example.com",
            "password": "securepass123",
            "consent_llm_processing": True,
        },
    )
    assert resp.status_code == 201
    data = resp.json()
    # Tokens are set as HttpOnly cookies, NOT in the JSON body
    assert data["message"] == "Registration successful"
    assert "access_token" in resp.cookies
    assert "refresh_token" in resp.cookies


@pytest.mark.asyncio
async def test_register_duplicate_email(client, test_user):
    """Registering with an existing email returns 409."""
    resp = await client.post(
        "/api/auth/register",
        json={
            "email": "test@example.com",
            "password": "anotherpass123",
            "consent_llm_processing": True,
        },
    )
    assert resp.status_code == 409
    assert resp.json()["detail"]["code"] == "AUTH_EMAIL_EXISTS"


@pytest.mark.asyncio
async def test_register_weak_password(client):
    """Password shorter than 8 chars is rejected with 422."""
    resp = await client.post(
        "/api/auth/register",
        json={
            "email": "weak@example.com",
            "password": "short",
            "consent_llm_processing": True,
        },
    )
    assert resp.status_code == 422


@pytest.mark.asyncio
async def test_register_invalid_email(client):
    """Malformed email is rejected with 422."""
    resp = await client.post(
        "/api/auth/register",
        json={
            "email": "not-an-email",
            "password": "validpassword123",
            "consent_llm_processing": True,
        },
    )
    assert resp.status_code == 422


@pytest.mark.asyncio
async def test_register_missing_fields(client):
    """Missing required fields returns 422."""
    resp = await client.post("/api/auth/register", json={})
    assert resp.status_code == 422


# ── Login ─────────────────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_login_success(client, test_user):
    """Valid credentials return success message and set auth cookies."""
    resp = await client.post(
        "/api/auth/login",
        json={
            "email": "test@example.com",
            "password": "testpassword123",
        },
    )
    assert resp.status_code == 200
    assert resp.json()["message"] == "Login successful"
    assert "access_token" in resp.cookies
    assert "refresh_token" in resp.cookies


@pytest.mark.asyncio
async def test_login_wrong_password(client, test_user):
    """Wrong password returns 401."""
    resp = await client.post(
        "/api/auth/login",
        json={
            "email": "test@example.com",
            "password": "wrongpassword",
        },
    )
    assert resp.status_code == 401
    assert resp.json()["detail"]["code"] == "AUTH_INVALID_CREDENTIALS"


@pytest.mark.asyncio
async def test_login_nonexistent_user(client):
    """Login with non-existent email returns 401."""
    resp = await client.post(
        "/api/auth/login",
        json={
            "email": "nobody@example.com",
            "password": "whatever123",
        },
    )
    assert resp.status_code == 401
    assert resp.json()["detail"]["code"] == "AUTH_INVALID_CREDENTIALS"


@pytest.mark.asyncio
async def test_login_missing_fields(client):
    """Login with missing fields returns 422."""
    resp = await client.post("/api/auth/login", json={"email": "test@example.com"})
    assert resp.status_code == 422


# ── Logout ────────────────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_logout(client, auth_headers):
    """Logout clears cookies and returns 200."""
    resp = await client.post("/api/auth/logout")
    assert resp.status_code == 200
    assert resp.json()["message"] == "Logged out successfully"


# ── Profile ───────────────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_get_profile(client, auth_headers):
    """Authenticated user can fetch their profile."""
    resp = await client.get("/api/auth/me", headers=auth_headers)
    assert resp.status_code == 200
    data = resp.json()
    assert data["email"] == "test@example.com"
    assert "id" in data
    assert "role" in data
    assert "created_at" in data


@pytest.mark.asyncio
async def test_get_profile_no_auth(client):
    """Unauthenticated request to /me returns 401."""
    resp = await client.get("/api/auth/me")
    assert resp.status_code == 401


@pytest.mark.asyncio
async def test_get_profile_bad_token(client):
    """Invalid Bearer token returns 401."""
    resp = await client.get(
        "/api/auth/me",
        headers={"Authorization": "Bearer invalid.token.here"},
    )
    assert resp.status_code == 401


@pytest.mark.asyncio
async def test_get_profile_malformed_header(client):
    """Malformed Authorization header (not Bearer) returns 401."""
    resp = await client.get(
        "/api/auth/me",
        headers={"Authorization": "Basic somebase64stuff"},
    )
    assert resp.status_code == 401


# ── Token refresh ─────────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_refresh_no_cookie(client):
    """Refresh with no cookie returns 401."""
    resp = await client.post("/api/auth/refresh")
    assert resp.status_code == 401
    assert resp.json()["detail"]["code"] == "AUTH_MISSING_REFRESH"


@pytest.mark.asyncio
async def test_refresh_invalid_cookie(client):
    """Refresh with an invalid token string returns 401."""
    client.cookies.set("refresh_token", "totally.invalid.jwt")
    resp = await client.post("/api/auth/refresh")
    assert resp.status_code == 401
    client.cookies.clear()


# ── GDPR ──────────────────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_data_export(client, auth_headers):
    """GDPR data export returns user data structure with all required keys."""
    resp = await client.get("/api/auth/me/data-export", headers=auth_headers)
    assert resp.status_code == 200
    data = resp.json()
    assert "user" in data
    assert "cvs" in data
    assert "job_searches" in data
    assert "generated_files" in data
    assert data["user"]["email"] == "test@example.com"


@pytest.mark.asyncio
async def test_data_export_no_auth(client):
    """Data export without auth returns 401."""
    resp = await client.get("/api/auth/me/data-export")
    assert resp.status_code == 401


@pytest.mark.asyncio
async def test_delete_account(client, auth_headers):
    """GDPR deletion returns 204 and makes the user inaccessible."""
    resp = await client.delete("/api/auth/me", headers=auth_headers)
    assert resp.status_code == 204

    # Verify user is gone — same token should now 401
    resp2 = await client.get("/api/auth/me", headers=auth_headers)
    assert resp2.status_code == 401


@pytest.mark.asyncio
async def test_delete_account_no_auth(client):
    """Account deletion without auth returns 401."""
    resp = await client.delete("/api/auth/me")
    assert resp.status_code == 401
