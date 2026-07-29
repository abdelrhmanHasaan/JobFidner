"""
File storage abstraction — local disk for dev, S3/GCS for production.

Strategy pattern: ``FILE_STORAGE_BACKEND`` in .env determines the active
implementation. Only ``local`` is fully implemented here; ``s3`` and ``gcs``
are skeleton placeholders that raise ``NotImplementedError`` until you wire
up the respective SDK.
"""

from __future__ import annotations

import logging
import os
import shutil
from pathlib import Path

from app.config import get_settings

logger = logging.getLogger(__name__)
settings = get_settings()

# Ensure local directories exist
UPLOADS_DIR = os.path.abspath(settings.uploads_dir)
GENERATED_DIR = os.path.abspath(settings.generated_dir)
os.makedirs(UPLOADS_DIR, exist_ok=True)
os.makedirs(GENERATED_DIR, exist_ok=True)


async def save_upload(content: bytes, filename: str) -> str:
    """
    Persist an uploaded file and return its storage path.

    The path is relative or absolute depending on the backend — callers
    should treat it as an opaque handle.
    """
    backend = settings.file_storage_backend

    if backend == "local":
        return _save_local(content, filename, UPLOADS_DIR)
    elif backend == "s3":
        return await _save_s3(content, filename)
    elif backend == "gcs":
        return await _save_gcs(content, filename)
    else:
        raise ValueError(f"Unknown FILE_STORAGE_BACKEND: {backend}")


async def get_generated_path(filename: str) -> str | None:
    """Return the full path to a generated file, or None if it doesn't exist."""
    backend = settings.file_storage_backend

    if backend == "local":
        path = os.path.join(GENERATED_DIR, filename)
        return path if os.path.exists(path) else None

    # S3/GCS: check object existence
    raise NotImplementedError(f"get_generated_path not implemented for {backend}")


async def delete_file(storage_path: str) -> None:
    """Delete a file from storage."""
    backend = settings.file_storage_backend

    if backend == "local":
        if os.path.exists(storage_path):
            os.remove(storage_path)
            logger.info("Deleted file: %s", storage_path)
        return

    raise NotImplementedError(f"delete_file not implemented for {backend}")


# ── Local disk implementation ──────────────────────────────────────────────

def _save_local(content: bytes, filename: str, directory: str) -> str:
    path = os.path.join(directory, filename)
    with open(path, "wb") as f:
        f.write(content)
    logger.info("Saved file locally: %s (%d bytes)", path, len(content))
    return path


# ── S3 skeleton ────────────────────────────────────────────────────────────

async def _save_s3(content: bytes, filename: str) -> str:
    """Save to S3. Requires ``boto3`` and ``S3_BUCKET`` / ``S3_REGION`` in env."""
    raise NotImplementedError(
        "S3 storage not yet implemented. Set FILE_STORAGE_BACKEND=local for now."
    )


# ── GCS skeleton ───────────────────────────────────────────────────────────

async def _save_gcs(content: bytes, filename: str) -> str:
    """Save to GCS. Requires ``google-cloud-storage`` and ``GCS_BUCKET`` in env."""
    raise NotImplementedError(
        "GCS storage not yet implemented. Set FILE_STORAGE_BACKEND=local for now."
    )
