"""
Rate limiter middleware — per-user/IP limits on expensive endpoints.

Uses slowapi (FastAPI-friendly wrapper around the ``limits`` library).
Limits are configurable and applied per-endpoint.
"""

from __future__ import annotations

from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from slowapi.util import get_remote_address
from starlette.requests import Request


def _get_key(request: Request) -> str:
    """
    Rate-limit key function: use authenticated user_id if available,
    otherwise fall back to IP address.
    """
    # If auth middleware has attached a user, use their ID
    user = getattr(request.state, "user_id", None)
    if user:
        return f"user:{user}"
    return get_remote_address(request)


# ── Limiter instance ───────────────────────────────────────────────────────

limiter = Limiter(key_func=_get_key)

# ── Rate limit constants (used as decorators on route functions) ───────────

UPLOAD_LIMIT = "10/hour"
SEARCH_LIMIT = "30/hour"
DRAFT_LIMIT = "20/hour"
TAILOR_LIMIT = "20/hour"
AUTH_LIMIT = "20/hour"
