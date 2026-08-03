"""
Admin metrics router — internal endpoint for request metrics and token spend.
"""

from __future__ import annotations

import logging
from datetime import date

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.dependencies import require_role
from app.database import get_db
from app.models.cv import CV
from app.models.job_search import JobSearch
from app.models.token_usage import TokenUsage
from app.models.user import User

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/admin", tags=["admin"])


@router.get("/metrics")
async def get_metrics(
    user: User = Depends(require_role(["admin"])),
    db: AsyncSession = Depends(get_db),
):
    """
    Internal metrics endpoint — returns aggregate usage stats.

    NOTE: In production, protect this with an admin-only auth check or
    serve it on a separate internal port.
    """
    today = date.today()

    # Total users
    user_count = (await db.execute(select(func.count(User.id)))).scalar() or 0

    # Total CVs
    cv_count = (await db.execute(select(func.count(CV.id)))).scalar() or 0

    # Total searches
    search_count = (await db.execute(select(func.count(JobSearch.id)))).scalar() or 0

    # Today's token usage
    token_result = await db.execute(
        select(
            func.sum(TokenUsage.input_tokens),
            func.sum(TokenUsage.output_tokens),
            func.sum(TokenUsage.total_tokens),
        ).where(TokenUsage.usage_date == today)
    )
    row = token_result.one()

    return {
        "users": {"total": user_count},
        "cvs": {"total": cv_count},
        "searches": {"total": search_count},
        "tokens_today": {
            "input": row[0] or 0,
            "output": row[1] or 0,
            "total": row[2] or 0,
        },
        "circuit_breakers": {
            "anthropic": __import__(
                "app.utils.resilience", fromlist=["anthropic_breaker"]
            ).anthropic_breaker.state,
            "adzuna": __import__(
                "app.utils.resilience", fromlist=["adzuna_breaker"]
            ).adzuna_breaker.state,
        },
    }
