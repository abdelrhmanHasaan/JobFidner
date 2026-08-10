"""
CV router — upload, clarify, get, edit, tailor.

Matches the API contract from the Node.js backend so the React frontend
works without changes.
"""

from __future__ import annotations

import hashlib
import json
import logging
import uuid

from fastapi import APIRouter, Depends, File, HTTPException, Request, UploadFile, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.dependencies import get_current_user
from app.database import get_db
from app.middleware.rate_limiter import TAILOR_LIMIT, UPLOAD_LIMIT, limiter
from app.models.cv import CV
from app.models.generated_file import GeneratedFile
from app.models.user import User
from app.schemas.cv import (
    ClarifyingQuestion,
    ClarifyRequest,
    CvClarifyResponse,
    CvData,
    CvEditRequest,
    CvGetResponse,
    CvUploadResponse,
    TailorRequest,
    TailorResponse,
    TemplateDescriptor,
)
from app.services.cv_extractor import extract_cv_data
from app.services.cv_generator import generate_cv_docx
from app.services.cv_parser import parse_cv_file
from app.services.file_storage import save_upload
from app.services.llm_router import check_token_budget
from app.utils.file_validation import validate_upload

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/cv", tags=["cv"])


@router.get("", response_model=list[dict])
async def list_cvs(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Get all CVs for the current user."""
    # BOLT OPTIMIZATION:
    # Explicitly projecting columns avoids loading the massive raw_text, template_json,
    # cv_data_json, preferences_json, and clarifying_questions_json columns into memory.
    result = await db.execute(
        select(CV.id, CV.original_filename, CV.created_at)
        .where(CV.user_id == user.id)
        .order_by(CV.created_at.desc())
    )
    # Iterate over rows directly since we are projecting specific columns
    cvs = result.all()
    return [
        {
            "id": cv.id,
            "original_filename": cv.original_filename,
            "created_at": cv.created_at
        }
        for cv in cvs
    ]

@router.post("/upload", response_model=CvUploadResponse, status_code=201)
@limiter.limit(UPLOAD_LIMIT)
async def upload_cv(
    request: Request,
    cv: UploadFile = File(..., description="CV file (.pdf or .docx)"),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Upload a CV file → parse → extract structured data → return clarifying questions."""
    # Check token budget before expensive LLM call
    await check_token_budget(user.id, db)

    # Validate file (size, extension, magic bytes)
    content = await validate_upload(cv)
    filename = cv.filename or "upload"

    # Save the raw file
    storage_path = await save_upload(content, f"{uuid.uuid4()}-{filename}")

    # Parse to raw text + template
    parsed = await parse_cv_file(content, filename)
    raw_text = parsed["rawText"]
    template = parsed["template"]

    # Extract structured data via Claude
    extracted = await extract_cv_data(raw_text, user_id=user.id, db=db)
    cv_data = extracted.get("cvData", {})
    clarifying_questions = extracted.get("clarifyingQuestions", [])

    # Persist to DB
    cv_record = CV(
        user_id=user.id,
        raw_text=raw_text,
        original_filename=filename,
        storage_path=storage_path,
        template_json=json.dumps(template),
        cv_data_json=json.dumps(cv_data),
        clarifying_questions_json=json.dumps(clarifying_questions),
    )
    db.add(cv_record)
    await db.flush()

    logger.info("CV uploaded and extracted: cv_id=%s user=%s", cv_record.id, user.id)

    return CvUploadResponse(
        cv_id=cv_record.id,
        cvData=CvData(**cv_data),
        template=TemplateDescriptor(**template),
        clarifyingQuestions=[ClarifyingQuestion(**q) for q in clarifying_questions],
    )


@router.post("/clarify", response_model=CvClarifyResponse)
async def clarify(
    body: ClarifyRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Merge clarifying answers into CV data as preferences."""
    cv_record = await _get_user_cv(body.cv_id, user.id, db)

    cv_data = json.loads(cv_record.cv_data_json or "{}")
    existing_prefs = cv_data.get("preferences", {}) or {}
    merged_prefs = {**existing_prefs, **body.answers}
    cv_data["preferences"] = merged_prefs

    cv_record.cv_data_json = json.dumps(cv_data)
    cv_record.preferences_json = json.dumps(merged_prefs)
    cv_record.clarifying_questions_json = json.dumps([])  # questions answered
    await db.flush()

    return CvClarifyResponse(cvData=CvData(**cv_data))


@router.get("/{cv_id}", response_model=CvGetResponse)
async def get_cv(
    cv_id: str,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Get existing CV data."""
    cv_record = await _get_user_cv(cv_id, user.id, db)

    cv_data = json.loads(cv_record.cv_data_json or "{}")
    template = json.loads(cv_record.template_json or "{}")
    questions = json.loads(cv_record.clarifying_questions_json or "[]")

    return CvGetResponse(
        cvData=CvData(**cv_data),
        template=TemplateDescriptor(**template),
        clarifyingQuestions=[ClarifyingQuestion(**q) for q in questions],
    )


@router.put("/{cv_id}", response_model=CvClarifyResponse)
async def edit_cv(
    cv_id: str,
    body: CvEditRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Manual edits to extracted CV data from the CV editor UI."""
    cv_record = await _get_user_cv(cv_id, user.id, db)

    existing = json.loads(cv_record.cv_data_json or "{}")
    merged = {**existing, **body.cvData.model_dump(exclude_none=True)}
    cv_record.cv_data_json = json.dumps(merged)
    await db.flush()

    return CvClarifyResponse(cvData=CvData(**merged))


@router.post("/{cv_id}/tailor", response_model=TailorResponse)
@limiter.limit(TAILOR_LIMIT)
async def tailor_cv(
    cv_id: str,
    body: TailorRequest,
    request: Request,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Generate a tailored .docx CV for a specific job."""
    cv_record = await _get_user_cv(cv_id, user.id, db)

    cv_data = json.loads(cv_record.cv_data_json or "{}")
    template = json.loads(cv_record.template_json or "{}")

    # Idempotency: check if we already generated this combo
    idempotency_key = hashlib.sha256(
        f"{user.id}:{cv_id}:{body.jobId}:tailored_cv".encode()
    ).hexdigest()

    existing = await db.execute(
        select(GeneratedFile).where(GeneratedFile.idempotency_key == idempotency_key)
    )
    existing_file = existing.scalar_one_or_none()
    if existing_file:
        return TailorResponse(
            filename=existing_file.storage_path.split("/")[-1].split("\\")[-1],
            downloadUrl=f"/api/download/{existing_file.storage_path.split('/')[-1].split(chr(92))[-1]}",
        )

    # Find the job title from the last search (if available)
    from app.models.job_search import JobSearch
    search_result = await db.execute(
        select(JobSearch).where(JobSearch.cv_id == cv_id).order_by(JobSearch.created_at.desc())
    )
    last_search = search_result.scalar_one_or_none()
    job_title = None
    if last_search and last_search.results_json:
        jobs = json.loads(last_search.results_json)
        job = next((j for j in jobs if str(j.get("id")) == str(body.jobId)), None)
        if job:
            job_title = job.get("title")

    # Generate
    result = await generate_cv_docx(cv_data, template, cv_id, job_title)

    # Record in DB
    gen_file = GeneratedFile(
        user_id=user.id,
        cv_id=cv_id,
        job_id=body.jobId,
        file_type="tailored_cv",
        storage_path=result["filepath"],
        idempotency_key=idempotency_key,
    )
    db.add(gen_file)
    await db.flush()

    return TailorResponse(
        filename=result["filename"],
        downloadUrl=f"/api/download/{result['filename']}",
    )


# ── Helpers ────────────────────────────────────────────────────────────────

async def _get_user_cv(cv_id: str, user_id: str, db: AsyncSession) -> CV:
    """Get a CV record, ensuring it belongs to the authenticated user."""
    result = await db.execute(select(CV).where(CV.id == cv_id))
    cv_record = result.scalar_one_or_none()

    if not cv_record:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"code": "CV_NOT_FOUND", "message": "CV not found."},
        )

    if cv_record.user_id != user_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={"code": "AUTH_UNAUTHORIZED", "message": "You don't have access to this resource."},
        )

    return cv_record
