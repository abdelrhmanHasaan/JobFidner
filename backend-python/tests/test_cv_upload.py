"""CV router tests — upload, list, get, edit, clarify, tailor."""

from __future__ import annotations

import io
from unittest.mock import AsyncMock, patch

import pytest

from tests.conftest import MOCK_CLAUDE_EXTRACTION

# ── Helpers ───────────────────────────────────────────────────────────────


def _fake_pdf() -> bytes:
    return b"%PDF-1.4 fake pdf content here for testing purposes only"


def _fake_docx() -> bytes:
    return b"PK\x03\x04 fake docx zip archive content here"


async def _upload_cv(
    client, auth_headers, content=None, filename="resume.pdf", mime="application/pdf"
):
    """Helper: upload a CV and return the parsed response."""
    content = content or _fake_pdf()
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
                "rawText": "Jane Doe Senior Engineer Python React",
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
            files={"cv": (filename, io.BytesIO(content), mime)},
            headers=auth_headers,
        )
    return resp


# ── Upload ────────────────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_upload_pdf_success(client, auth_headers):
    """Uploading a valid PDF returns 201 with extracted CV data and questions."""
    resp = await _upload_cv(client, auth_headers)
    assert resp.status_code == 201
    data = resp.json()
    assert "cv_id" in data
    assert data["cvData"]["fullName"] == "Jane Doe"
    assert isinstance(data["clarifyingQuestions"], list)
    assert len(data["clarifyingQuestions"]) > 0


@pytest.mark.asyncio
async def test_upload_docx_success(client, auth_headers):
    """Uploading a valid DOCX returns 201."""
    resp = await _upload_cv(
        client,
        auth_headers,
        content=_fake_docx(),
        filename="resume.docx",
        mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    )
    assert resp.status_code == 201
    assert "cv_id" in resp.json()


@pytest.mark.asyncio
async def test_upload_no_file(client, auth_headers):
    """Upload with no file returns 422."""
    resp = await client.post("/api/cv/upload", headers=auth_headers)
    assert resp.status_code == 422


@pytest.mark.asyncio
async def test_upload_wrong_type(client, auth_headers):
    """Uploading an unsupported file type (txt) returns 422."""
    resp = await client.post(
        "/api/cv/upload",
        files={"cv": ("resume.txt", io.BytesIO(b"plain text content"), "text/plain")},
        headers=auth_headers,
    )
    assert resp.status_code == 422


@pytest.mark.asyncio
async def test_upload_no_auth(client):
    """Upload without auth returns 401."""
    resp = await client.post(
        "/api/cv/upload",
        files={"cv": ("resume.pdf", io.BytesIO(_fake_pdf()), "application/pdf")},
    )
    assert resp.status_code == 401


@pytest.mark.asyncio
async def test_upload_empty_file(client, auth_headers):
    """Upload with empty file content returns 422."""
    resp = await client.post(
        "/api/cv/upload",
        files={"cv": ("resume.pdf", io.BytesIO(b""), "application/pdf")},
        headers=auth_headers,
    )
    assert resp.status_code == 422


@pytest.mark.asyncio
async def test_upload_magic_bytes_mismatch(client, auth_headers):
    """PDF extension but DOCX magic bytes returns 422."""
    resp = await client.post(
        "/api/cv/upload",
        files={"cv": ("resume.pdf", io.BytesIO(_fake_docx()), "application/pdf")},
        headers=auth_headers,
    )
    assert resp.status_code == 422


# ── List CVs ──────────────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_list_cvs_empty(client, auth_headers):
    """List CVs with no uploads returns empty list."""
    resp = await client.get("/api/cv", headers=auth_headers)
    assert resp.status_code == 200
    assert resp.json() == []


@pytest.mark.asyncio
async def test_list_cvs_after_upload(client, auth_headers):
    """List CVs after uploading one returns that CV."""
    await _upload_cv(client, auth_headers)
    resp = await client.get("/api/cv", headers=auth_headers)
    assert resp.status_code == 200
    cvs = resp.json()
    assert len(cvs) == 1
    assert "id" in cvs[0]
    assert "original_filename" in cvs[0]


@pytest.mark.asyncio
async def test_list_cvs_no_auth(client):
    """List CVs without auth returns 401."""
    resp = await client.get("/api/cv")
    assert resp.status_code == 401


# ── Get CV ────────────────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_get_cv_success(client, auth_headers):
    """Get a CV by ID returns full CV data."""
    upload = await _upload_cv(client, auth_headers)
    cv_id = upload.json()["cv_id"]

    resp = await client.get(f"/api/cv/{cv_id}", headers=auth_headers)
    assert resp.status_code == 200
    data = resp.json()
    assert "cvData" in data
    assert "clarifyingQuestions" in data


@pytest.mark.asyncio
async def test_get_cv_not_found(client, auth_headers):
    """Get a non-existent CV returns 404."""
    resp = await client.get("/api/cv/nonexistent-id-123", headers=auth_headers)
    assert resp.status_code == 404
    assert resp.json()["detail"]["code"] == "CV_NOT_FOUND"


@pytest.mark.asyncio
async def test_get_cv_wrong_user(client, auth_headers, db_session):
    """Another user cannot access someone else's CV — returns 403."""
    from app.auth.security import create_access_token, hash_password
    from app.models.user import User

    # Upload CV as test_user (auth_headers)
    upload = await _upload_cv(client, auth_headers)
    cv_id = upload.json()["cv_id"]

    # Create a second user
    other_user = User(
        email="other@example.com",
        hashed_password=hash_password("otherpass123"),
        consent_llm_processing=True,
    )
    db_session.add(other_user)
    await db_session.commit()
    other_token = create_access_token(other_user.id)
    other_headers = {"Authorization": f"Bearer {other_token}"}

    resp = await client.get(f"/api/cv/{cv_id}", headers=other_headers)
    assert resp.status_code == 403
    assert resp.json()["detail"]["code"] == "AUTH_UNAUTHORIZED"


@pytest.mark.asyncio
async def test_get_cv_no_auth(client, auth_headers):
    """Get CV without auth returns 401."""
    upload = await _upload_cv(client, auth_headers)
    cv_id = upload.json()["cv_id"]
    resp = await client.get(f"/api/cv/{cv_id}")
    assert resp.status_code == 401


# ── Edit CV ───────────────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_edit_cv_success(client, auth_headers):
    """PUT /api/cv/{id} merges updated fields into existing CV data."""
    upload = await _upload_cv(client, auth_headers)
    cv_id = upload.json()["cv_id"]

    resp = await client.put(
        f"/api/cv/{cv_id}",
        json={"cvData": {"fullName": "Jane Updated", "headline": "Lead Engineer"}},
        headers=auth_headers,
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["cvData"]["fullName"] == "Jane Updated"
    assert data["cvData"]["headline"] == "Lead Engineer"


@pytest.mark.asyncio
async def test_edit_cv_not_found(client, auth_headers):
    """PUT on non-existent CV returns 404."""
    resp = await client.put(
        "/api/cv/nonexistent-id",
        json={"cvData": {"fullName": "Nobody"}},
        headers=auth_headers,
    )
    assert resp.status_code == 404


@pytest.mark.asyncio
async def test_edit_cv_no_auth(client, auth_headers):
    """PUT without auth returns 401."""
    upload = await _upload_cv(client, auth_headers)
    cv_id = upload.json()["cv_id"]
    resp = await client.put(f"/api/cv/{cv_id}", json={"cvData": {"fullName": "X"}})
    assert resp.status_code == 401


# ── Clarify CV ────────────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_clarify_cv_success(client, auth_headers):
    """POST /api/cv/clarify merges answers into preferences and clears questions."""
    upload = await _upload_cv(client, auth_headers)
    cv_id = upload.json()["cv_id"]

    resp = await client.post(
        "/api/cv/clarify",
        json={"cv_id": cv_id, "answers": {"jobType": "Full-time", "remote": "Remote only"}},
        headers=auth_headers,
    )
    assert resp.status_code == 200
    data = resp.json()
    assert "cvData" in data
    # Verify preferences were stored
    prefs = data["cvData"].get("preferences", {})
    assert prefs.get("jobType") == "Full-time"
    assert prefs.get("remote") == "Remote only"


@pytest.mark.asyncio
async def test_clarify_cv_not_found(client, auth_headers):
    """Clarify on non-existent CV returns 404."""
    resp = await client.post(
        "/api/cv/clarify",
        json={"cv_id": "nonexistent-id", "answers": {}},
        headers=auth_headers,
    )
    assert resp.status_code == 404


@pytest.mark.asyncio
async def test_clarify_cv_no_auth(client, auth_headers):
    """Clarify without auth returns 401."""
    upload = await _upload_cv(client, auth_headers)
    cv_id = upload.json()["cv_id"]
    resp = await client.post("/api/cv/clarify", json={"cv_id": cv_id, "answers": {}})
    assert resp.status_code == 401
