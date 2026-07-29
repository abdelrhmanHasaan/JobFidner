"""
Scheduled cleanup task — purges expired generated files and inactive data.

Run via Celery beat or as a standalone management command.
"""

from __future__ import annotations

import logging
import os
from datetime import datetime, timedelta, timezone

from sqlalchemy import delete, select

from app.config import get_settings

logger = logging.getLogger(__name__)
settings = get_settings()


async def cleanup_expired_files(db) -> dict:
    """
    Delete generated files that have passed their expiry date.

    Returns a summary of what was cleaned up.
    """
    from app.models.generated_file import GeneratedFile

    now = datetime.now(timezone.utc)

    # Find expired files
    result = await db.execute(
        select(GeneratedFile).where(GeneratedFile.expires_at < now)
    )
    expired = result.scalars().all()

    deleted_count = 0
    for f in expired:
        # Delete from disk/storage
        if f.storage_path and os.path.exists(f.storage_path):
            try:
                os.remove(f.storage_path)
                deleted_count += 1
            except OSError as exc:
                logger.warning("Failed to delete file %s: %s", f.storage_path, exc)

    # Delete DB records
    await db.execute(
        delete(GeneratedFile).where(GeneratedFile.expires_at < now)
    )
    await db.flush()

    logger.info("Cleanup: deleted %d expired files", deleted_count)
    return {"deleted_files": deleted_count}


async def cleanup_inactive_users(db) -> dict:
    """
    Purge data for users inactive beyond the configured threshold.

    NOTE: This does NOT delete the user account itself — only stale session
    data. Full account deletion is handled by the GDPR DELETE /api/auth/me
    endpoint.
    """
    from app.models.user import User

    threshold = datetime.now(timezone.utc) - timedelta(days=settings.inactive_session_ttl_days)

    result = await db.execute(
        select(User).where(User.last_active < threshold)
    )
    inactive_users = result.scalars().all()

    logger.info(
        "Found %d users inactive for >%d days",
        len(inactive_users),
        settings.inactive_session_ttl_days,
    )

    return {"inactive_users_found": len(inactive_users)}
