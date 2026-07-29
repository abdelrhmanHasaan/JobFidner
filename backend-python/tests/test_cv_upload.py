"""CV upload and extraction tests."""

from __future__ import annotations

import io
import json
from unittest.mock import AsyncMock, patch

import pytest

from tests.conftest import MOCK_CLAUDE_EXTRACTION


@pytest.mark.asyncio
@patch("app.routers.cv.extract_cv_data", new_callable=AsyncMock, return_value=MOCK_CLAUDE_EXTRACTION)
@patch("app.routers.cv.parse_cv_file", new_callable=AsyncMock, return_value={
    "rawText": "Jane Doe\nSenior Engineer\nPython, React",
    "template": {"hasTemplate": False, "sections": [], "reason": "PDF"},
})
@patch("app.routers.cv.check_token_budget", new_callable=AsyncMock)
async def test_upload_pdf(mock_budget, mock_parse, mock_extract, client, auth_headers):
    """Uploading a valid PDF returns extracted CV data."""
    # Create a fake PDF (magic bytes %PDF)
    fake_pdf = b"%PDF-1.4 fake pdf content here for testing purposes"

    resp = await client.post(
        "/api/cv/upload",
        files={"cv": ("resume.pdf", io.BytesIO(fake_pdf), "application/pdf")},
        headers=auth_headers,
    )
    assert resp.status_code == 201
    data = resp.json()
    assert "cv_id" in data
    assert data["cvData"]["fullName"] == "Jane Doe"
    assert len(data["clarifyingQuestions"]) > 0


@pytest.mark.asyncio
async def test_upload_no_file(client, auth_headers):
    """Upload with no file returns 422."""
    resp = await client.post("/api/cv/upload", headers=auth_headers)
    assert resp.status_code == 422


@pytest.mark.asyncio
async def test_upload_wrong_type(client, auth_headers):
    """Uploading an unsupported file type returns 422."""
    resp = await client.post(
        "/api/cv/upload",
        files={"cv": ("resume.txt", io.BytesIO(b"plain text"), "text/plain")},
        headers=auth_headers,
    )
    assert resp.status_code == 422


@pytest.mark.asyncio
async def test_upload_no_auth(client):
    """Upload without auth returns 401."""
    fake_pdf = b"%PDF-1.4 fake content"
    resp = await client.post(
        "/api/cv/upload",
        files={"cv": ("resume.pdf", io.BytesIO(fake_pdf), "application/pdf")},
    )
    assert resp.status_code == 401
