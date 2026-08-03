"""
File upload validation — size limits, extension whitelist, magic-byte checks.

Catches mismatched extensions (e.g. a .pdf that's actually a .exe) at the
upload boundary before any processing happens.
"""

from __future__ import annotations

import logging

from fastapi import HTTPException, UploadFile, status

from app.config import get_settings

logger = logging.getLogger(__name__)

settings = get_settings()

# ── Allowed types ──────────────────────────────────────────────────────────

ALLOWED_EXTENSIONS = {".pdf", ".docx"}

# Magic bytes for file type verification
MAGIC_SIGNATURES = {
    ".pdf": b"%PDF",
    ".docx": b"PK",  # DOCX is a ZIP archive (PK = 0x50 0x4B)
}


# ── Public API ─────────────────────────────────────────────────────────────


async def validate_upload(file: UploadFile) -> bytes:
    """
    Validate and read an uploaded file. Returns the raw bytes.

    Checks:
    1. File extension is in the whitelist.
    2. File size does not exceed the configured limit.
    3. Magic bytes match the declared extension.

    Raises ``HTTPException`` on any validation failure.
    """
    # 1. Extension check
    filename = file.filename or ""
    ext = ""
    if "." in filename:
        ext = "." + filename.rsplit(".", 1)[-1].lower()

    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail={
                "code": "CV_INVALID_FILE_TYPE",
                "message": f"Unsupported file type '{ext}'. Upload .pdf or .docx.",
            },
        )

    # 2. Read + size check
    content = await file.read()
    if len(content) > settings.max_upload_bytes:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail={
                "code": "CV_FILE_TOO_LARGE",
                "message": f"File exceeds the {settings.max_upload_size_mb} MB limit.",
            },
        )

    if len(content) == 0:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail={
                "code": "CV_EMPTY_FILE",
                "message": "Uploaded file is empty.",
            },
        )

    # 3. Magic-byte check
    expected_magic = MAGIC_SIGNATURES.get(ext)
    if expected_magic and not content[: len(expected_magic)].startswith(expected_magic):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail={
                "code": "CV_MAGIC_BYTES_MISMATCH",
                "message": f"File content doesn't match its '{ext}' extension.",
            },
        )

    logger.info("File validated: %s (%d bytes)", filename, len(content))
    return content
