"""
Auth router — registration, login, profile, GDPR data export & deletion.
"""

from __future__ import annotations

import logging
from datetime import UTC, datetime

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.dependencies import get_current_user
from app.auth.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
    hash_password,
    verify_password,
)
from app.config import get_settings

settings = get_settings()
from app.database import get_db
from app.middleware.rate_limiter import limiter
from app.models.cv import CV
from app.models.generated_file import GeneratedFile
from app.models.job_search import JobSearch
from app.models.user import User
from app.schemas.auth import LoginRequest, RegisterRequest, UserProfile

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/auth", tags=["auth"])

AUTH_LIMIT = "20/hour"


def _set_auth_cookies(response: Response, access_token: str, refresh_token: str):
    response.set_cookie(
        key="access_token",
        value=access_token,
        httponly=True,
        secure=True,
        samesite="lax",
        max_age=settings.jwt_expiry_minutes * 60,
    )
    response.set_cookie(
        key="refresh_token",
        value=refresh_token,
        httponly=True,
        secure=True,
        samesite="lax",
        max_age=settings.jwt_refresh_expiry_days * 24 * 60 * 60,
    )


def _clear_auth_cookies(response: Response):
    response.delete_cookie("access_token", httponly=True, secure=True, samesite="lax")
    response.delete_cookie("refresh_token", httponly=True, secure=True, samesite="lax")


@router.post("/register", status_code=201)
@limiter.limit(AUTH_LIMIT)
async def register(
    request: Request,
    response: Response,
    body: RegisterRequest,
    db: AsyncSession = Depends(get_db),
):
    """Register a new user with email + password."""
    # Check if email already exists
    result = await db.execute(select(User).where(User.email == body.email))
    if result.scalar_one_or_none():
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={
                "code": "AUTH_EMAIL_EXISTS",
                "message": "An account with this email already exists.",
            },
        )

    user = User(
        email=body.email,
        hashed_password=hash_password(body.password),
        consent_llm_processing=body.consent_llm_processing,
        consent_given_at=datetime.now(UTC) if body.consent_llm_processing else None,
    )
    db.add(user)
    await db.flush()

    access_token = create_access_token(user.id)
    refresh_token = create_refresh_token(user.id)

    _set_auth_cookies(response, access_token, refresh_token)
    logger.info("User registered: %s", user.id)
    return {"message": "Registration successful"}


@router.post("/login")
@limiter.limit(AUTH_LIMIT)
async def login(
    request: Request,
    response: Response,
    body: LoginRequest,
    db: AsyncSession = Depends(get_db),
):
    """Authenticate with email + password."""
    result = await db.execute(select(User).where(User.email == body.email))
    user = result.scalar_one_or_none()

    if not user or not verify_password(body.password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={"code": "AUTH_INVALID_CREDENTIALS", "message": "Invalid email or password."},
        )

    user.last_active = datetime.now(UTC)
    await db.flush()

    access_token = create_access_token(user.id)
    refresh_token = create_refresh_token(user.id)

    _set_auth_cookies(response, access_token, refresh_token)
    return {"message": "Login successful"}


@router.post("/logout")
async def logout(response: Response):
    """Clears authentication cookies."""
    _clear_auth_cookies(response)
    return {"message": "Logged out successfully"}


@router.post("/refresh")
async def refresh(request: Request, response: Response, db: AsyncSession = Depends(get_db)):
    """Refresh access token using refresh token from cookie."""
    token = request.cookies.get("refresh_token")

    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={"code": "AUTH_MISSING_REFRESH", "message": "No refresh token provided."},
        )

    try:
        payload = decode_token(token)
        if payload.get("type") != "refresh":
            raise ValueError("Not a refresh token")
        user_id = payload["sub"]
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={
                "code": "AUTH_TOKEN_EXPIRED",
                "message": "Refresh token is invalid or expired.",
            },
        )

    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()
    if not user:
        raise HTTPException(
            status_code=404, detail={"code": "AUTH_USER_NOT_FOUND", "message": "User not found."}
        )

    new_access = create_access_token(user_id)
    new_refresh = create_refresh_token(user_id)

    _set_auth_cookies(response, new_access, new_refresh)
    return {"message": "Tokens refreshed"}


@router.get("/me", response_model=UserProfile)
async def get_me(user: User = Depends(get_current_user)):
    """Get current user profile."""
    return UserProfile(
        id=user.id,
        email=user.email,
        role=user.role,
        consent_llm_processing=user.consent_llm_processing,
        created_at=user.created_at,
        last_active=user.last_active,
    )


@router.get("/me/data-export")
async def data_export(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """GDPR data export — returns all data associated with the user."""
    from app.models.cv import CV
    from app.models.job_search import JobSearch
    from app.models.generated_file import GeneratedFile

    # Optimization: project only required columns instead of loading the full models
    # which avoids fetching heavy TEXT/JSON columns (raw_text, cv_data_json, results_json, etc.)
    cvs = (
        await db.execute(
            select(CV.id, CV.original_filename, CV.created_at).where(CV.user_id == user.id)
        )
    ).all()

    searches = (
        await db.execute(
            select(
                JobSearch.id, JobSearch.keywords, JobSearch.location, JobSearch.created_at
            ).where(JobSearch.user_id == user.id)
        )
    ).all()

    files = (
        await db.execute(
            select(GeneratedFile.id, GeneratedFile.file_type, GeneratedFile.created_at).where(
                GeneratedFile.user_id == user.id
            )
        )
    ).all()

    return {
        "user": {
            "id": user.id,
            "email": user.email,
            "created_at": str(user.created_at),
        },
        "cvs": [
            {"id": cv.id, "filename": cv.original_filename, "created_at": str(cv.created_at)}
            for cv in cvs
        ],
        "job_searches": [
            {
                "id": s.id,
                "keywords": s.keywords,
                "location": s.location,
                "created_at": str(s.created_at),
            }
            for s in searches
        ],
        "generated_files": [
            {"id": f.id, "type": f.file_type, "created_at": str(f.created_at)} for f in files
        ],
    }


@router.delete("/me", status_code=204)
async def delete_account(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """GDPR deletion — permanently delete the user and all associated data."""
    await db.execute(delete(User).where(User.id == user.id))
    await db.flush()
    logger.info("User deleted (GDPR): %s", user.id)
