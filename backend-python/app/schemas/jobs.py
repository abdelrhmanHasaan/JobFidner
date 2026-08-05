"""Job search request/response schemas."""

from __future__ import annotations

from pydantic import BaseModel, Field


class JobSearchRequest(BaseModel):
    """Payload for POST /api/jobs/search."""

    cv_id: str
    location: str | None = None
    remoteOnly: bool = False
    keywordsOverride: str | None = None


class ScoredJob(BaseModel):
    """A single job listing enriched with match scores."""

    id: str
    title: str
    company: str
    location: str
    description: str | None = None
    url: str | None = None
    salaryMin: float | None = None
    salaryMax: float | None = None
    source: str = "adzuna"
    postedAt: str | None = None
    matchScore: int | None = None
    matchReason: str | None = None
    missingKeywords: list[str] = []


class JobSearchResponse(BaseModel):
    """Returned after searching + scoring jobs."""

    jobs: list[ScoredJob]
    attribution: str = Field(
        default="Powered by Adzuna",
        description="Required attribution per Adzuna's branding guidelines",
    )
