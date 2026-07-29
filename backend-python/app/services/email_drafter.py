"""
Email drafter — Claude drafts a concise application email.

Direct port of backend/services/emailDrafter.js with prompt injection guards.
"""

from __future__ import annotations

import json
import logging

from sqlalchemy.ext.asyncio import AsyncSession

from app.services.llm_router import ask_for_text
from app.utils.prompt_guard import sanitise_for_prompt

logger = logging.getLogger(__name__)

SYSTEM_PROMPT = """You write concise, human-sounding job application emails. No purple prose,
no generic filler like "I am excited to apply". Reference 1-2 specific, genuine overlaps between
the candidate's real experience and the job's actual requirements. Keep the body under 180 words.
Return ONLY valid JSON: { "subject": string, "body": string }"""


async def draft_email(
    cv_data: dict,
    job: dict,
    user_id: str | None = None,
    db: AsyncSession | None = None,
) -> dict:
    """
    Draft an application email for a specific job.

    Returns ``{"subject": str, "body": str}``
    """
    # Sanitise the job description to prevent prompt injection
    safe_description = sanitise_for_prompt((job.get("description") or "")[:1200])

    job_payload = {
        "title": job.get("title", ""),
        "company": job.get("company", ""),
        "description": safe_description,
    }

    user_prompt = (
        f"Candidate CV data:\n{json.dumps(cv_data)}\n\n"
        f"Job:\n{json.dumps(job_payload)}\n\n"
        "Draft a short application email from the candidate to the hiring team."
    )

    return await ask_for_json(
        SYSTEM_PROMPT, user_prompt, max_tokens=800, user_id=user_id, db=db
    )
