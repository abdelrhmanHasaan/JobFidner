"""
Job matcher — Claude scores each job listing 0-100 against CV data.

Direct port of backend/services/matcher.js with prompt injection guards.
"""

from __future__ import annotations

import json
import logging

from sqlalchemy.ext.asyncio import AsyncSession

from app.services.llm_router import TokenBudgetExceeded, ask_for_json
from app.utils.prompt_guard import sanitise_for_prompt

logger = logging.getLogger(__name__)

SYSTEM_PROMPT = """You are a job-matching engine. Given a candidate's structured CV data and a list
of job listings, score how well each job fits the candidate from 0-100, and give a one-sentence
reason plus up to 3 missing keywords/skills the candidate could add or learn to strengthen their fit.
Be honest and discriminating - not everything is a 90+. Return ONLY valid JSON:

{ "results": [ { "jobId": string, "score": number, "reason": string, "missingKeywords": string[] } ] }"""


async def score_jobs(
    cv_data: dict,
    jobs: list[dict],
    user_id: str | None = None,
    db: AsyncSession | None = None,
) -> list[dict]:
    """
    Score a list of jobs against CV data using Claude.

    Returns the same job dicts enriched with ``matchScore``, ``matchReason``,
    and ``missingKeywords``.
    """
    if not jobs:
        return []

    # Trim descriptions to keep the prompt compact
    trimmed = [
        {
            "jobId": j["id"],
            "title": j["title"],
            "company": j["company"],
            "location": j["location"],
            "description": sanitise_for_prompt(
                (j.get("description") or "")[:700]
            ),
        }
        for j in jobs
    ]

    user_prompt = (
        f"Candidate CV data:\n{json.dumps(cv_data)}\n\n"
        f"Job listings:\n{json.dumps(trimmed)}\n\n"
        "Score each job."
    )

    result = await ask_for_json(
        SYSTEM_PROMPT, user_prompt, max_tokens=3000, user_id=user_id, db=db
    )
    scores = result.get("results", [])
    score_map = {str(s["jobId"]): s for s in scores}

    scored_jobs = []
    for j in jobs:
        match = score_map.get(str(j["id"]), {})
        scored_jobs.append(
            {
                **j,
                "matchScore": match.get("score"),
                "matchReason": match.get("reason"),
                "missingKeywords": match.get("missingKeywords", []),
            }
        )

    scored_jobs.sort(key=lambda x: (x.get("matchScore") or -1), reverse=True)
    return scored_jobs
