"""
Job search — queries the Adzuna API with an extensible provider pattern.

Direct port of backend/services/jobSearch.js with:
- httpx async client with request timeouts
- Circuit breaker on Adzuna calls
- Provider-agnostic normalised result shape (ready for Jooble, USAJobs, etc.)
"""

from __future__ import annotations

import logging
import re

import httpx

from app.config import get_settings
from app.utils.resilience import adzuna_breaker, retry_with_backoff

logger = logging.getLogger(__name__)
settings = get_settings()

# Shared async HTTP client with timeouts
_http_client: httpx.AsyncClient | None = None


def _get_http_client() -> httpx.AsyncClient:
    global _http_client
    if _http_client is None:
        _http_client = httpx.AsyncClient(timeout=httpx.Timeout(30.0))
    return _http_client


# ── Adzuna provider ────────────────────────────────────────────────────────


@retry_with_backoff(
    max_retries=2,
    base_delay=1.0,
    retryable_exceptions=(httpx.HTTPStatusError, httpx.ConnectError, httpx.ReadTimeout),
)
@adzuna_breaker
async def _search_adzuna(
    keywords: str,
    location: str | None,
    page: int = 1,
    results_per_page: int = 20,
) -> list[dict]:
    """Query Adzuna's job search API and return normalised results."""
    if not settings.adzuna_app_id or not settings.adzuna_app_key:
        raise ValueError(
            "ADZUNA_APP_ID / ADZUNA_APP_KEY are not set in .env. "
            "Register free at https://developer.adzuna.com/"
        )

    url = f"https://api.adzuna.com/v1/api/jobs/{settings.adzuna_country}/search/{page}"
    params = {
        "app_id": settings.adzuna_app_id,
        "app_key": settings.adzuna_app_key,
        "results_per_page": results_per_page,
        "what": keywords,
        "content-type": "application/json",
    }
    if location:
        params["where"] = location

    client = _get_http_client()
    resp = await client.get(url, params=params)
    resp.raise_for_status()
    data = resp.json()

    return [
        {
            "id": str(r.get("id", "")),
            "title": r.get("title", ""),
            "company": (r.get("company") or {}).get("display_name", "Unknown"),
            "location": (r.get("location") or {}).get("display_name", location or "Unspecified"),
            "description": r.get("description", ""),
            "url": r.get("redirect_url", ""),
            "salaryMin": r.get("salary_min"),
            "salaryMax": r.get("salary_max"),
            "source": "adzuna",
            "postedAt": r.get("created", ""),
        }
        for r in data.get("results", [])
    ]


# ── Public API ─────────────────────────────────────────────────────────────


async def search_jobs(
    keywords: str,
    location: str | None = None,
    remote_only: bool = False,
    page: int = 1,
    results_per_page: int = 20,
) -> list[dict]:
    """
    Search for jobs across all configured providers.

    Currently Adzuna only. To add a new provider:
    1. Write a ``_search_<provider>()`` function returning the same shape.
    2. Call it here and merge results.
    """
    results = await _search_adzuna(keywords, location, page, results_per_page)

    if remote_only:
        results = [
            r
            for r in results
            if re.search(
                r"remote",
                r.get("title", "") + r.get("location", "") + r.get("description", ""),
                re.IGNORECASE,
            )
        ]

    return results
