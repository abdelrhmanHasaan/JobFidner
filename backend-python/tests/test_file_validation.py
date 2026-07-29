"""File validation utility tests."""

from __future__ import annotations

import io
import pytest
from unittest.mock import AsyncMock

from fastapi import HTTPException, UploadFile

from app.utils.file_validation import validate_upload


def _make_upload(content: bytes, filename: str) -> UploadFile:
    """Create a mock UploadFile."""
    return UploadFile(file=io.BytesIO(content), filename=filename)


@pytest.mark.asyncio
async def test_valid_pdf():
    """Valid PDF passes all checks."""
    content = b"%PDF-1.4 some pdf content"
    upload = _make_upload(content, "resume.pdf")
    result = await validate_upload(upload)
    assert result == content


@pytest.mark.asyncio
async def test_valid_docx():
    """Valid DOCX (PK signature) passes."""
    content = b"PK\x03\x04 some docx zip content"
    upload = _make_upload(content, "resume.docx")
    result = await validate_upload(upload)
    assert result == content


@pytest.mark.asyncio
async def test_wrong_extension():
    """Unsupported extension raises 422."""
    upload = _make_upload(b"some content", "resume.txt")
    with pytest.raises(HTTPException) as exc_info:
        await validate_upload(upload)
    assert exc_info.value.status_code == 422
    assert exc_info.value.detail["code"] == "CV_INVALID_FILE_TYPE"


@pytest.mark.asyncio
async def test_empty_file():
    """Empty file raises 422."""
    upload = _make_upload(b"", "resume.pdf")
    with pytest.raises(HTTPException) as exc_info:
        await validate_upload(upload)
    assert exc_info.value.status_code == 422
    assert exc_info.value.detail["code"] == "CV_EMPTY_FILE"


@pytest.mark.asyncio
async def test_magic_bytes_mismatch():
    """PDF extension with non-PDF content raises 422."""
    upload = _make_upload(b"PK\x03\x04 actually a zip", "sneaky.pdf")
    with pytest.raises(HTTPException) as exc_info:
        await validate_upload(upload)
    assert exc_info.value.status_code == 422
    assert exc_info.value.detail["code"] == "CV_MAGIC_BYTES_MISMATCH"
