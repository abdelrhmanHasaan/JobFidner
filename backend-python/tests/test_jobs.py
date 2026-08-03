"""Jobs router tests — search, scoring, caching, and recent searches."""

from __future__ import annotations

from unittest.mock import AsyncMock, patch

import pytest

from tests.conftest import MOCK_JOB, MOCK_SCORED_JOB

# ── Helpers ───────────────────────────────────────────────────────────────


async def _create_cv(client, auth_headers) -> str:
    """Upload a mock CV and return its ID."""
    import io
    from unittest.mock import AsyncMock, patch

    from tests.conftest import MOCK_CLAUDE_EXTRACTION

    with (
        patch(
            "app.routers.cv.extract_cv_data",
            new_callable=AsyncMock,
            return_value=MOCK_CLAUDE_EXTRACTION,
        ),
        patch(
            "app.routers.cv.parse_cv_file",
            new_callable=AsyncMock,
            return_value={
                "rawText": "Jane Doe Senior Engineer Python",
                "template": {"hasTemplate": False, "sections": [], "reason": "PDF"},
            },
        ),
        patch("app.routers.cv.check_token_budget", new_callable=AsyncMock),
        patch(
            "app.routers.cv.save_upload", new_callable=AsyncMock, return_value="/uploads/test.pdf"
        ),
    ):
        resp = await client.post(
            "/api/cv/upload",
            files={"cv": ("resume.pdf", io.BytesIO(b"%PDF-1.4 fake"), "application/pdf")},
            headers=auth_headers,
        )
    assert resp.status_code == 201
    return resp.json()["cv_id"]


# ── Search ────────────────────────────────────────────────────────────────


@pytest.mark.asyncio
@patch("app.routers.jobs.check_token_budget", new_callable=AsyncMock)
@patch("app.routers.jobs.score_jobs", new_callable=AsyncMock, return_value=[MOCK_SCORED_JOB])
@patch("app.routers.jobs.search_jobs", new_callable=AsyncMock, return_value=[MOCK_JOB])
@patch("app.routers.jobs.cache_get", new_callable=AsyncMock, return_value=None)
@patch("app.routers.jobs.cache_set", new_callable=AsyncMock)
async def test_job_search_success(
    mock_cache_set, mock_cache_get, mock_search, mock_score, mock_budget, client, auth_headers
):
    """Successful job search returns scored, ranked jobs."""
    cv_id = await _create_cv(client, auth_headers)

    resp = await client.post(
        "/api/jobs/search",
        json={
            "cv_id": cv_id,
            "keywordsOverride": "Python Developer",
            "location": "Remote",
            "remoteOnly": True,
        },
        headers=auth_headers,
    )

    assert resp.status_code == 200
    jobs = resp.json()["jobs"]
    assert len(jobs) == 1
    assert jobs[0]["title"] == "Senior Python Developer"
    assert jobs[0]["matchScore"] == 85


@pytest.mark.asyncio
@patch("app.routers.jobs.check_token_budget", new_callable=AsyncMock)
@patch("app.routers.jobs.score_jobs", new_callable=AsyncMock, return_value=[MOCK_SCORED_JOB])
@patch("app.routers.jobs.search_jobs", new_callable=AsyncMock, return_value=[MOCK_JOB])
@patch("app.routers.jobs.cache_get", new_callable=AsyncMock, return_value=None)
@patch("app.routers.jobs.cache_set", new_callable=AsyncMock)
async def test_job_search_auto_keywords(
    mock_cache_set, mock_cache_get, mock_search, mock_score, mock_budget, client, auth_headers
):
    """Job search without keywordsOverride auto-builds from CV headline + skills."""
    cv_id = await _create_cv(client, auth_headers)

    resp = await client.post(
        "/api/jobs/search",
        json={
            "cv_id": cv_id,
            # No keywordsOverride — should auto-build from CV data
        },
        headers=auth_headers,
    )

    assert resp.status_code == 200
    assert len(resp.json()["jobs"]) == 1


@pytest.mark.asyncio
async def test_job_search_invalid_cv_id(client, auth_headers):
    """Searching with a non-existent CV ID returns 404."""
    with patch("app.routers.jobs.check_token_budget", new_callable=AsyncMock):
        resp = await client.post(
            "/api/jobs/search",
            json={
                "cv_id": "nonexistent-cv-id",
            },
            headers=auth_headers,
        )

    assert resp.status_code == 404
    assert resp.json()["detail"]["code"] == "CV_NOT_FOUND"


@pytest.mark.asyncio
async def test_job_search_no_auth(client):
    """Job search without auth returns 401."""
    resp = await client.post("/api/jobs/search", json={"cv_id": "any-id"})
    assert resp.status_code == 401


@pytest.mark.asyncio
async def test_job_search_missing_cv_id(client, auth_headers):
    """Job search without cv_id body field returns 422."""
    resp = await client.post("/api/jobs/search", json={}, headers=auth_headers)
    assert resp.status_code == 422


@pytest.mark.asyncio
@patch("app.routers.jobs.check_token_budget", new_callable=AsyncMock)
@patch("app.routers.jobs.cache_get", new_callable=AsyncMock, return_value=[MOCK_SCORED_JOB])
async def test_job_search_cache_hit(mock_cache_get, mock_budget, client, auth_headers):
    """Job search returns cached results when available (no LLM call)."""
    cv_id = await _create_cv(client, auth_headers)

    resp = await client.post(
        "/api/jobs/search",
        json={
            "cv_id": cv_id,
            "keywordsOverride": "Python",
        },
        headers=auth_headers,
    )

    assert resp.status_code == 200
    assert len(resp.json()["jobs"]) == 1


@pytest.mark.asyncio
async def test_job_search_wrong_user_cv(client, auth_headers, db_session):
    """Searching with another user's CV returns 403."""
    from app.auth.security import create_access_token, hash_password
    from app.models.user import User

    # Upload CV as test_user
    cv_id = await _create_cv(client, auth_headers)

    # Create a second user and try to search with test_user's CV
    other_user = User(
        email="other2@example.com",
        hashed_password=hash_password("otherpass123"),
        consent_llm_processing=True,
    )
    db_session.add(other_user)
    await db_session.commit()
    other_token = create_access_token(other_user.id)
    other_headers = {"Authorization": f"Bearer {other_token}"}

    with patch("app.routers.jobs.check_token_budget", new_callable=AsyncMock):
        resp = await client.post("/api/jobs/search", json={"cv_id": cv_id}, headers=other_headers)

    assert resp.status_code == 403
    assert resp.json()["detail"]["code"] == "AUTH_UNAUTHORIZED"


# ── Recent Searches ───────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_get_recent_searches_empty(client, auth_headers):
    """Recent searches returns empty list when no searches done yet."""
    resp = await client.get("/api/jobs/searches", headers=auth_headers)
    assert resp.status_code == 200
    assert resp.json() == []


@pytest.mark.asyncio
@patch("app.routers.jobs.check_token_budget", new_callable=AsyncMock)
@patch("app.routers.jobs.score_jobs", new_callable=AsyncMock, return_value=[MOCK_SCORED_JOB])
@patch("app.routers.jobs.search_jobs", new_callable=AsyncMock, return_value=[MOCK_JOB])
@patch("app.routers.jobs.cache_get", new_callable=AsyncMock, return_value=None)
@patch("app.routers.jobs.cache_set", new_callable=AsyncMock)
async def test_get_recent_searches_after_search(
    mock_cs, mock_cg, mock_sj, mock_sc, mock_b, client, auth_headers
):
    """Recent searches returns the search after one is performed."""
    cv_id = await _create_cv(client, auth_headers)
    await client.post(
        "/api/jobs/search",
        json={"cv_id": cv_id, "keywordsOverride": "Python"},
        headers=auth_headers,
    )

    resp = await client.get("/api/jobs/searches", headers=auth_headers)
    assert resp.status_code == 200
    searches = resp.json()
    assert len(searches) == 1
    assert searches[0]["keywords"] == "Python"
    assert "id" in searches[0]
    assert "cv_id" in searches[0]


@pytest.mark.asyncio
async def test_get_recent_searches_no_auth(client):
    """Recent searches without auth returns 401."""
    resp = await client.get("/api/jobs/searches")
    assert resp.status_code == 401
