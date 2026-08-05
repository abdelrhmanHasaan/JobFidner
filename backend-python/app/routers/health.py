"""
Health check router — deep health check reporting DB, Redis, and external API status.
"""

from __future__ import annotations

import logging

from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.database import get_db
from app.schemas.common import HealthCheck
from app.utils.resilience import adzuna_breaker, anthropic_breaker

logger = logging.getLogger(__name__)
settings = get_settings()
router = APIRouter(prefix="/api", tags=["health"])


@router.get("/health", response_model=HealthCheck)
async def health_check(db: AsyncSession = Depends(get_db)):
    """
    Deep health check — reports status of all critical dependencies.

    Returns 200 if at least the DB is reachable; includes degraded status
    for non-critical components (Redis, external APIs).
    """
    checks = {}

    # Database
    try:
        await db.execute(text("SELECT 1"))
        checks["database"] = {"status": "ok"}
    except Exception as exc:
        checks["database"] = {"status": "error", "detail": str(exc)}

    # Redis
    if settings.redis_url:
        try:
            import redis.asyncio as aioredis

            r = aioredis.from_url(settings.redis_url)
            await r.ping()
            await r.aclose()
            checks["redis"] = {"status": "ok"}
        except Exception as exc:
            checks["redis"] = {"status": "error", "detail": str(exc)}
    else:
        checks["redis"] = {"status": "skipped", "detail": "REDIS_URL not configured"}

    # Anthropic circuit breaker status
    checks["anthropic"] = {
        "status": "ok" if anthropic_breaker.state == "closed" else anthropic_breaker.state,
        "circuit_state": anthropic_breaker.state,
    }

    # Adzuna circuit breaker status
    checks["adzuna"] = {
        "status": "ok" if adzuna_breaker.state == "closed" else adzuna_breaker.state,
        "circuit_state": adzuna_breaker.state,
    }

    # Determine overall status
    db_ok = checks["database"]["status"] == "ok"
    all_ok = all(c.get("status") in ("ok", "skipped") for c in checks.values())

    if not db_ok:
        overall = "unhealthy"
    elif not all_ok:
        overall = "degraded"
    else:
        overall = "healthy"

    return HealthCheck(status=overall, checks=checks)
