"""Email drafter router tests — draft, idempotency, auth, and error cases."""

from __future__ import annotations

import io
from unittest.mock import AsyncMock, patch

import pytest

from tests.conftest import MOCK_SCORED_JOB

MOCK_EMAIL_DRAFT = {
    "subject": "Application for Senior Python Developer",
    "body": "Dear Hiring Manager,\n\nI am excited to apply...",
    "recipientHint": "hiring@startupco.com",
}

MOCK_DRAFT_RESPONSE = {
    "subject": MOCK_EMAIL_DRAFT["subject"],
    "body": MOCK_EMAIL_DRAFT["body"],
    "recipientHint": MOCK_EMAIL_DRAFT["recipientHint"],
}


# ── Helpers ───────────────────────────────────────────────────────────────


async def _create_cv_with_search(client, auth_headers) -> tuple[str, str]:
    """Create a CV and a job search record; return (cv_id, job_id)."""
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
        cv_resp = await client.post(
            "/api/cv/upload",
            files={"cv": ("resume.pdf", io.BytesIO(b"%PDF-1.4 fake"), "application/pdf")},
            headers=auth_headers,
        )
    cv_id = cv_resp.json()["cv_id"]
    job_id = MOCK_SCORED_JOB["id"]

    # Inject a job search record directly
    with (
        patch("app.routers.jobs.check_token_budget", new_callable=AsyncMock),
        patch(
            "app.routers.jobs.score_jobs", new_callable=AsyncMock, return_value=[MOCK_SCORED_JOB]
        ),
        patch(
            "app.routers.jobs.search_jobs", new_callable=AsyncMock, return_value=[MOCK_SCORED_JOB]
        ),
        patch("app.routers.jobs.cache_get", new_callable=AsyncMock, return_value=None),
        patch("app.routers.jobs.cache_set", new_callable=AsyncMock),
    ):
        await client.post(
            "/api/jobs/search",
            json={"cv_id": cv_id, "keywordsOverride": "Python"},
            headers=auth_headers,
        )

    return cv_id, job_id


# ── Draft Email ───────────────────────────────────────────────────────────


@pytest.mark.asyncio
@patch("app.routers.email.check_token_budget", new_callable=AsyncMock)
@patch("app.routers.email.draft_email", new_callable=AsyncMock, return_value=MOCK_DRAFT_RESPONSE)
async def test_draft_email_success(mock_draft, mock_budget, client, auth_headers):
    """Drafting an email for a valid job returns subject, body, and recipientHint."""
    cv_id, job_id = await _create_cv_with_search(client, auth_headers)

    resp = await client.post(
        "/api/email/draft",
        json={
            "cv_id": cv_id,
            "jobId": job_id,
        },
        headers=auth_headers,
    )

    assert resp.status_code == 200
    data = resp.json()
    assert "draft" in data
    assert "job" in data
    assert data["draft"]["subject"] == MOCK_EMAIL_DRAFT["subject"]
    assert "body" in data["draft"]
    assert data["job"]["title"] == "Senior Python Developer"


@pytest.mark.asyncio
@patch("app.routers.email.check_token_budget", new_callable=AsyncMock)
@patch("app.routers.email.draft_email", new_callable=AsyncMock, return_value=MOCK_DRAFT_RESPONSE)
async def test_draft_email_idempotent(mock_draft, mock_budget, client, auth_headers):
    """Drafting the same email twice returns cached result (draft_email called once)."""
    cv_id, job_id = await _create_cv_with_search(client, auth_headers)
    payload = {"cv_id": cv_id, "jobId": job_id}

    resp1 = await client.post("/api/email/draft", json=payload, headers=auth_headers)
    resp2 = await client.post("/api/email/draft", json=payload, headers=auth_headers)

    assert resp1.status_code == 200
    assert resp2.status_code == 200
    # LLM should only be called once (idempotency key reuse)
    assert mock_draft.call_count == 1


@pytest.mark.asyncio
async def test_draft_email_cv_not_found(client, auth_headers):
    """Drafting for a non-existent CV returns 404."""
    with patch("app.routers.email.check_token_budget", new_callable=AsyncMock):
        resp = await client.post(
            "/api/email/draft",
            json={
                "cv_id": "nonexistent-cv",
                "jobId": "any-job",
            },
            headers=auth_headers,
        )
    assert resp.status_code == 404
    assert resp.json()["detail"]["code"] == "CV_NOT_FOUND"


@pytest.mark.asyncio
async def test_draft_email_no_search_results(client, auth_headers):
    """Drafting when no job searches exist for the CV returns 404."""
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
                "rawText": "Jane Doe",
                "template": {"hasTemplate": False, "sections": [], "reason": "PDF"},
            },
        ),
        patch("app.routers.cv.check_token_budget", new_callable=AsyncMock),
        patch(
            "app.routers.cv.save_upload", new_callable=AsyncMock, return_value="/uploads/test.pdf"
        ),
    ):
        cv_resp = await client.post(
            "/api/cv/upload",
            files={"cv": ("resume.pdf", io.BytesIO(b"%PDF-1.4 fake"), "application/pdf")},
            headers=auth_headers,
        )
    cv_id = cv_resp.json()["cv_id"]

    # Draft without doing a job search first
    with patch("app.routers.email.check_token_budget", new_callable=AsyncMock):
        resp = await client.post(
            "/api/email/draft",
            json={
                "cv_id": cv_id,
                "jobId": "some-job-id",
            },
            headers=auth_headers,
        )

    assert resp.status_code == 404
    assert resp.json()["detail"]["code"] == "JOB_NOT_FOUND"


@pytest.mark.asyncio
async def test_draft_email_job_not_in_results(client, auth_headers):
    """Drafting for a job ID not present in search results returns 404."""
    cv_id, _ = await _create_cv_with_search(client, auth_headers)

    with patch("app.routers.email.check_token_budget", new_callable=AsyncMock):
        resp = await client.post(
            "/api/email/draft",
            json={
                "cv_id": cv_id,
                "jobId": "job-that-doesnt-exist",
            },
            headers=auth_headers,
        )

    assert resp.status_code == 404
    assert resp.json()["detail"]["code"] == "JOB_NOT_FOUND"


@pytest.mark.asyncio
async def test_draft_email_no_auth(client):
    """Email draft without auth returns 401."""
    resp = await client.post("/api/email/draft", json={"cv_id": "x", "jobId": "y"})
    assert resp.status_code == 401


@pytest.mark.asyncio
async def test_draft_email_missing_fields(client, auth_headers):
    """Email draft with missing required fields returns 422."""
    resp = await client.post("/api/email/draft", json={}, headers=auth_headers)
    assert resp.status_code == 422


@pytest.mark.asyncio
async def test_draft_email_wrong_user_cv(client, auth_headers, db_session):
    """Another user cannot draft emails using someone else's CV — returns 403."""
    from app.auth.security import create_access_token, hash_password
    from app.models.user import User

    cv_id, job_id = await _create_cv_with_search(client, auth_headers)

    other_user = User(
        email="email_other@example.com",
        hashed_password=hash_password("pass123456"),
        consent_llm_processing=True,
    )
    db_session.add(other_user)
    await db_session.commit()
    other_headers = {"Authorization": f"Bearer {create_access_token(other_user.id)}"}

    with patch("app.routers.email.check_token_budget", new_callable=AsyncMock):
        resp = await client.post(
            "/api/email/draft",
            json={
                "cv_id": cv_id,
                "jobId": job_id,
            },
            headers=other_headers,
        )

    assert resp.status_code == 403
    assert resp.json()["detail"]["code"] == "AUTH_UNAUTHORIZED"
