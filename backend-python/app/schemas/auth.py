"""Auth request/response schemas."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, EmailStr, Field


class RegisterRequest(BaseModel):
    """User registration payload."""

    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    consent_llm_processing: bool = Field(
        default=False,
        description="Explicit consent to send CV content to a third-party LLM (Anthropic).",
    )


class LoginRequest(BaseModel):
    """User login payload."""

    email: EmailStr
    password: str


class TokenResponse(BaseModel):
    """Returned on successful register/login."""

    access_token: str
    refresh_token: str
    token_type: str = "bearer"


class RefreshRequest(BaseModel):
    """Refresh an expired access token."""

    refresh_token: str


class UserProfile(BaseModel):
    """Public user profile."""

    id: str
    email: str
    role: str
    consent_llm_processing: bool
    created_at: datetime
    last_active: datetime
