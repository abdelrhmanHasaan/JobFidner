"""CV request/response schemas — matches the existing Node.js API contract."""

from __future__ import annotations

from pydantic import BaseModel, Field


# ── Nested structures (match the Claude extraction output) ─────────────

class Experience(BaseModel):
    title: str
    company: str
    startDate: str | None = None
    endDate: str | None = None
    bullets: list[str] = []


class Education(BaseModel):
    degree: str
    institution: str
    year: str | None = None


class ClarifyingQuestion(BaseModel):
    id: str
    question: str
    type: str = "single_select"  # single_select | multi_select | text
    options: list[str] = []


class CvData(BaseModel):
    """Structured CV data produced by Claude extraction."""
    fullName: str | None = None
    email: str | None = None
    phone: str | None = None
    location: str | None = None
    headline: str | None = None
    summary: str | None = None
    skills: list[str] = []
    experience: list[Experience] = []
    education: list[Education] = []
    certifications: list[str] = []
    languages: list[str] = []
    preferences: dict | None = None


class TemplateDescriptor(BaseModel):
    """Lightweight template descriptor detected from DOCX."""
    hasTemplate: bool = False
    sections: list[dict] = []
    reason: str = ""


# ── Requests ───────────────────────────────────────────────────────────

class ClarifyRequest(BaseModel):
    """Submit answers to clarifying questions."""
    cv_id: str
    answers: dict[str, str] = Field(
        ..., description="Mapping of question ID → answer text"
    )


class CvEditRequest(BaseModel):
    """Manual edits to extracted CV data."""
    cvData: CvData


class TailorRequest(BaseModel):
    """Request a tailored CV for a specific job."""
    jobId: str


# ── Responses ──────────────────────────────────────────────────────────

class CvUploadResponse(BaseModel):
    """Returned after a successful CV upload + extraction."""
    cv_id: str
    cvData: CvData
    template: TemplateDescriptor
    clarifyingQuestions: list[ClarifyingQuestion] = []


class CvClarifyResponse(BaseModel):
    """Returned after clarifying answers are merged."""
    cvData: CvData


class CvGetResponse(BaseModel):
    """Returned when fetching existing CV data."""
    cvData: CvData
    template: TemplateDescriptor
    clarifyingQuestions: list[ClarifyingQuestion] = []


class TailorResponse(BaseModel):
    """Returned after generating a tailored CV."""
    filename: str
    downloadUrl: str
