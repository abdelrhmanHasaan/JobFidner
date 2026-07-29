"""
TTL cache — Redis-backed in production, in-memory fallback for local dev.

Used to cache job search results for identical queries within a short window
to reduce API spend on Adzuna + Anthropic scoring calls.
"""

from __future__ import annotations

import hashlib
import json
import logging
from typing import Any, Optional

from cachetools import TTLCache

from app.config import get_settings

logger = logging.getLogger(__name__)

settings = get_settings()

# ── In-memory fallback ─────────────────────────────────────────────────────

_memory_cache: TTLCache = TTLCache(maxsize=512, ttl=900)  # 15 min TTL


# ── Redis client (lazy init) ──────────────────────────────────────────────

_redis_client = None


async def _get_redis():
    """Lazy-initialize async Redis client."""
    global _redis_client
    if _redis_client is not None:
        return _redis_client
    if not settings.redis_url:
        return None
    try:
        import redis.asyncio as aioredis
        _redis_client = aioredis.from_url(settings.redis_url, decode_responses=True)
        await _redis_client.ping()
        logger.info("Redis cache connected at %s", settings.redis_url)
        return _redis_client
    except Exception as exc:
        logger.warning("Redis unavailable, falling back to in-memory cache: %s", exc)
        _redis_client = None
        return None


# ── Public API ─────────────────────────────────────────────────────────────

def make_cache_key(*parts: str) -> str:
    """Create a deterministic cache key from arbitrary string parts."""
    raw = "|".join(str(p) for p in parts)
    return hashlib.sha256(raw.encode()).hexdigest()


async def cache_get(key: str) -> Optional[Any]:
    """Get a value from the cache (Redis first, then memory fallback)."""
    r = await _get_redis()
    if r is not None:
        try:
            val = await r.get(f"cache:{key}")
            return json.loads(val) if val else None
        except Exception:
            pass
    return _memory_cache.get(key)


async def cache_set(key: str, value: Any, ttl: int = 900) -> None:
    """Store a value in the cache."""
    r = await _get_redis()
    if r is not None:
        try:
            await r.setex(f"cache:{key}", ttl, json.dumps(value, default=str))
            return
        except Exception:
            pass
    _memory_cache[key] = value


async def cache_delete(key: str) -> None:
    """Remove a value from the cache."""
    r = await _get_redis()
    if r is not None:
        try:
            await r.delete(f"cache:{key}")
        except Exception:
            pass
    _memory_cache.pop(key, None)
