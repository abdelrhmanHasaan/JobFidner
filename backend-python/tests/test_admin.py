"""Admin metrics router tests — access control and metrics structure."""

from __future__ import annotations

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.security import create_access_token, hash_password
from app.models.user import User

# ── Helpers ───────────────────────────────────────────────────────────────


async def _make_admin(db_session: AsyncSession) -> dict:
    """Create an admin user and return auth headers."""
    admin = User(
        email="admin@example.com",
        hashed_password=hash_password("adminpass123"),
        consent_llm_processing=True,
        role="admin",
    )
    db_session.add(admin)
    await db_session.commit()
    token = create_access_token(admin.id)
    return {"Authorization": f"Bearer {token}"}


# ── Access Control ────────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_admin_metrics_as_admin(client, db_session):
    """Admin user can access /api/admin/metrics."""
    admin_headers = await _make_admin(db_session)
    resp = await client.get("/api/admin/metrics", headers=admin_headers)
    assert resp.status_code == 200


@pytest.mark.asyncio
async def test_admin_metrics_as_regular_user(client, auth_headers):
    """Regular user gets 403 on admin endpoint."""
    resp = await client.get("/api/admin/metrics", headers=auth_headers)
    assert resp.status_code == 403


@pytest.mark.asyncio
async def test_admin_metrics_no_auth(client):
    """Unauthenticated request to admin endpoint returns 401."""
    resp = await client.get("/api/admin/metrics")
    assert resp.status_code == 401


# ── Metrics Structure ─────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_admin_metrics_structure(client, db_session):
    """Admin metrics response contains all required top-level keys."""
    admin_headers = await _make_admin(db_session)
    resp = await client.get("/api/admin/metrics", headers=admin_headers)

    assert resp.status_code == 200
    data = resp.json()

    assert "users" in data
    assert "cvs" in data
    assert "searches" in data
    assert "tokens_today" in data
    assert "circuit_breakers" in data

    assert "total" in data["users"]
    assert "total" in data["cvs"]
    assert "total" in data["searches"]

    assert "input" in data["tokens_today"]
    assert "output" in data["tokens_today"]
    assert "total" in data["tokens_today"]

    assert "anthropic" in data["circuit_breakers"]
    assert "adzuna" in data["circuit_breakers"]


@pytest.mark.asyncio
async def test_admin_metrics_counts_users(client, db_session, test_user):
    """Admin metrics user count reflects actual DB state."""
    admin_headers = await _make_admin(db_session)
    resp = await client.get("/api/admin/metrics", headers=admin_headers)

    data = resp.json()
    # At least test_user + admin user
    assert data["users"]["total"] >= 2


@pytest.mark.asyncio
async def test_admin_metrics_zero_tokens_fresh(client, db_session):
    """Fresh test DB has zero tokens used today."""
    admin_headers = await _make_admin(db_session)
    resp = await client.get("/api/admin/metrics", headers=admin_headers)

    data = resp.json()
    assert data["tokens_today"]["total"] == 0
    assert data["tokens_today"]["input"] == 0
    assert data["tokens_today"]["output"] == 0
