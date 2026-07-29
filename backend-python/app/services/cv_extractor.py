"""
CV data extraction — sends raw CV text to Claude for structured extraction
and clarifying-question generation.

Direct port of backend/services/cvExtractor.js with prompt-injection guards.
"""

from __future__ import annotations

import json
import logging

from sqlalchemy.ext.asyncio import AsyncSession

from app.services.llm_router import TokenBudgetExceeded, ask_for_json
from app.utils.prompt_guard import wrap_user_data

logger = logging.getLogger(__name__)

SYSTEM_PROMPT = """You are a precise CV/resume parsing engine embedded in a job-search product.
You extract structured data from raw CV text and flag anything that's missing, ambiguous,
or would materially affect job matching (target role, seniority, location/remote preference,
work authorization, salary expectations, availability).

Rules:
- Never invent facts that aren't in the text. If something is genuinely absent, leave it null
  or empty and add a clarifying question instead of guessing.
- Only ask clarifying questions that change how job search or the CV would be tailored.
  Do not ask more than 6 questions. Do not ask about things already stated in the CV.
- Each clarifying question must include 2-5 short "options" (buttons), since the UI presents
  these as tappable choices, plus allow "type" to be "single_select", "multi_select", or "text"
  for genuinely open-ended answers (e.g. desired job titles).
- Return ONLY valid JSON, no prose, matching exactly this shape:

{
  "cvData": {
    "fullName": string|null,
    "email": string|null,
    "phone": string|null,
    "location": string|null,
    "headline": string|null,
    "summary": string|null,
    "skills": string[],
    "experience": [
      { "title": string, "company": string, "startDate": string|null, "endDate": string|null, "bullets": string[] }
    ],
    "education": [
      { "degree": string, "institution": string, "year": string|null }
    ],
    "certifications": string[],
    "languages": string[]
  },
  "clarifyingQuestions": [
    { "id": string, "question": string, "type": "single_select"|"multi_select"|"text", "options": string[] }
  ]
}"""


async def extract_cv_data(
    raw_text: str,
    user_id: str | None = None,
    db: AsyncSession | None = None,
) -> dict:
    """
    Send raw CV text to Claude for structured extraction.

    Returns ``{"cvData": {...}, "clarifyingQuestions": [...]}``
    """
    # Sanitise and wrap the CV text to guard against prompt injection
    safe_text = wrap_user_data(raw_text, tag="candidate_cv")

    user_prompt = (
        "Here is the raw extracted text of a candidate's CV:\n\n"
        f"{safe_text}\n\n"
        "Extract the structured JSON per the schema."
    )

    return await ask_for_json(
        SYSTEM_PROMPT, user_prompt, max_tokens=3000, user_id=user_id, db=db
    )
