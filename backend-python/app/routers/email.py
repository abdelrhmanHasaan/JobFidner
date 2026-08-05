"""
Email router — draft application emails.

This app intentionally never sends email on the user's behalf. The frontend
offers "copy" and a mailto: link so the user reviews and sends it themselves.
"""

from __future__ import annotations

import hashlib
import json
import logging

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.dependencies import get_current_user
from app.database import get_db
from app.middleware.rate_limiter import DRAFT_LIMIT, limiter
from app.models.cv import CV
from app.models.generated_file import GeneratedFile
from app.models.job_search import JobSearch
from app.models.user import User
from app.schemas.email import EmailDraft, EmailDraftRequest, EmailDraftResponse
from app.services.email_drafter import draft_email
from app.services.llm_router import check_token_budget

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/email", tags=["email"])


@router.post("/draft", response_model=EmailDraftResponse)
@limiter.limit(DRAFT_LIMIT)
async def draft(
    request: Request,
    body: EmailDraftRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Draft an application email for a specific job."""
    await check_token_budget(user.id, db)

    # Get CV data
    cv_result = await db.execute(select(CV).where(CV.id == body.cv_id))
    cv_record = cv_result.scalar_one_or_none()
    if not cv_record:
        raise HTTPException(
            status_code=404, detail={"code": "CV_NOT_FOUND", "message": "CV not found."}
        )
    if cv_record.user_id != user.id:
        raise HTTPException(
            status_code=403, detail={"code": "AUTH_UNAUTHORIZED", "message": "Not your CV."}
        )

    cv_data = json.loads(cv_record.cv_data_json or "{}")

    # Find the job in the user's last search results
    search_result = await db.execute(
        select(JobSearch).where(JobSearch.cv_id == body.cv_id).order_by(JobSearch.created_at.desc())
    )
    last_search = search_result.scalar_one_or_none()
    if not last_search or not last_search.results_json:
        raise HTTPException(
            status_code=404,
            detail={"code": "JOB_NOT_FOUND", "message": "No job search results found for this CV."},
        )

    jobs = json.loads(last_search.results_json)
    job = next((j for j in jobs if str(j.get("id")) == str(body.jobId)), None)
    if not job:
        raise HTTPException(
            status_code=404,
            detail={
                "code": "JOB_NOT_FOUND",
                "message": "Job not found in this session's last search results.",
            },
        )

    # Idempotency: check for cached draft
    idempotency_key = hashlib.sha256(
        f"{user.id}:{body.cv_id}:{body.jobId}:email_draft".encode()
    ).hexdigest()

    existing = await db.execute(
        select(GeneratedFile).where(GeneratedFile.idempotency_key == idempotency_key)
    )
    existing_file = existing.scalar_one_or_none()
    if existing_file and existing_file.storage_path:
        try:
            cached_draft = json.loads(existing_file.storage_path)
            return EmailDraftResponse(
                draft=EmailDraft(**cached_draft),
                job={"title": job.get("title", ""), "company": job.get("company", "")},
            )
        except json.JSONDecodeError:
            pass  # fall through to regenerate

    # Generate draft
    draft_result = await draft_email(cv_data, job, user_id=user.id, db=db)

    # Store for idempotency (email drafts are small, store as JSON in storage_path)
    gen_file = GeneratedFile(
        user_id=user.id,
        cv_id=body.cv_id,
        job_id=body.jobId,
        file_type="email_draft",
        storage_path=json.dumps(draft_result),
        idempotency_key=idempotency_key,
    )
    db.add(gen_file)
    await db.commit()

    return EmailDraftResponse(
        draft=EmailDraft(**draft_result),
        job={"title": job.get("title", ""), "company": job.get("company", "")},
    )
