"""
Jobs router — search for jobs and score them against CV data.

Includes TTL caching for identical queries and Adzuna attribution.
"""

from __future__ import annotations

import hashlib
import json
import logging

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.dependencies import get_current_user
from app.database import get_db
from app.middleware.rate_limiter import SEARCH_LIMIT, limiter
from app.models.cv import CV
from app.models.job_search import JobSearch
from app.models.user import User
from app.schemas.jobs import JobSearchRequest, JobSearchResponse, ScoredJob
from app.services.job_search import search_jobs
from app.services.llm_router import check_token_budget
from app.services.matcher import score_jobs
from app.utils.cache import cache_get, cache_set, make_cache_key

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/jobs", tags=["jobs"])


@router.post("/search", response_model=JobSearchResponse)
@limiter.limit(SEARCH_LIMIT)
async def search(
    request: Request,
    body: JobSearchRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Search for jobs, score them against the user's CV, return ranked results."""
    # Check token budget
    await check_token_budget(user.id, db)

    # Get CV data
    result = await db.execute(select(CV).where(CV.id == body.cv_id))
    cv_record = result.scalar_one_or_none()
    if not cv_record:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"code": "CV_NOT_FOUND", "message": "CV not found."},
        )
    if cv_record.user_id != user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={"code": "AUTH_UNAUTHORIZED", "message": "You don't have access to this CV."},
        )

    cv_data = json.loads(cv_record.cv_data_json or "{}")

    # Build keywords
    keywords = body.keywordsOverride
    if not keywords:
        parts = [cv_data.get("headline", "")]
        parts.extend((cv_data.get("skills") or [])[:5])
        keywords = " ".join(p for p in parts if p)

    location = body.location or (cv_data.get("preferences") or {}).get("location")
    remote_only = body.remoteOnly or ((cv_data.get("preferences") or {}).get("remote") == "Remote only")

    # Check cache for identical query
    cache_key = make_cache_key(keywords, location or "", str(remote_only), body.cv_id)
    cached = await cache_get(cache_key)
    if cached:
        logger.info("Cache hit for job search: %s", cache_key[:16])
        return JobSearchResponse(jobs=[ScoredJob(**j) for j in cached])

    # Search
    raw_jobs = await search_jobs(keywords, location, remote_only)

    # Score
    scored = await score_jobs(cv_data, raw_jobs, user_id=user.id, db=db)

    # Cache results for 15 minutes
    await cache_set(cache_key, scored, ttl=900)

    # Persist search record
    query_hash = hashlib.sha256(f"{keywords}|{location}|{remote_only}".encode()).hexdigest()
    search_record = JobSearch(
        user_id=user.id,
        cv_id=body.cv_id,
        query_hash=query_hash,
        keywords=keywords,
        location=location,
        results_json=json.dumps(scored, default=str),
    )
    db.add(search_record)
    await db.commit()

    return JobSearchResponse(jobs=[ScoredJob(**j) for j in scored])

@router.get("/searches")
async def get_recent_searches(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Get the 5 most recent job searches for the current user."""
    # ⚡ Bolt Optimization:
    # Explicitly project only the columns we need. We specifically avoid fetching
    # the massive `results_json` text column, which reduces memory consumption
    # and speeds up database row parsing significantly.
    result = await db.execute(
        select(
            JobSearch.id,
            JobSearch.cv_id,
            JobSearch.keywords,
            JobSearch.location,
            JobSearch.created_at
        )
        .where(JobSearch.user_id == user.id)
        .order_by(JobSearch.created_at.desc())
        .limit(5)
    )
    searches = result.all()

    # Don't return the heavy results_json payload for the list view
    return [
        {
            "id": s.id,
            "cv_id": s.cv_id,
            "keywords": s.keywords,
            "location": s.location,
            "created_at": s.created_at
        }
        for s in searches
    ]
