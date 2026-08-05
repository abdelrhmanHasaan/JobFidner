"""
Resilience utilities — retry with exponential backoff and circuit breaker.

Applied to all outbound calls (Anthropic, Adzuna) so transient failures
don't crash the request and sustained outages don't flood the provider.
"""

from __future__ import annotations

import asyncio
import functools
import logging
import random
import time
from collections.abc import Callable
from typing import Any

logger = logging.getLogger(__name__)


# ── Retry with exponential backoff ─────────────────────────────────────────


def retry_with_backoff(
    max_retries: int = 3,
    base_delay: float = 1.0,
    max_delay: float = 30.0,
    retryable_exceptions: tuple = (Exception,),
):
    """
    Decorator: retries an async function with jittered exponential backoff.

    Usage::

        @retry_with_backoff(max_retries=3, retryable_exceptions=(httpx.HTTPStatusError,))
        async def call_external_api():
            ...
    """

    def decorator(func: Callable) -> Callable:
        @functools.wraps(func)
        async def wrapper(*args: Any, **kwargs: Any) -> Any:
            last_exc = None
            for attempt in range(max_retries + 1):
                try:
                    return await func(*args, **kwargs)
                except retryable_exceptions as exc:
                    last_exc = exc
                    if attempt == max_retries:
                        logger.error(
                            "Max retries (%d) reached for %s: %s",
                            max_retries,
                            func.__name__,
                            exc,
                        )
                        raise
                    delay = min(base_delay * (2**attempt), max_delay)
                    jitter = random.uniform(0, delay * 0.5)
                    total_delay = delay + jitter
                    logger.warning(
                        "Retry %d/%d for %s in %.1fs: %s",
                        attempt + 1,
                        max_retries,
                        func.__name__,
                        total_delay,
                        exc,
                    )
                    await asyncio.sleep(total_delay)
            raise last_exc  # type: ignore[misc]

        return wrapper

    return decorator


# ── Circuit breaker ────────────────────────────────────────────────────────


class CircuitBreaker:
    """
    Simple circuit breaker.

    - **Closed** (default): requests flow through. Failures are counted.
    - **Open**: after ``failure_threshold`` consecutive failures the circuit
      opens and all requests immediately raise ``CircuitBreakerOpen`` for
      ``recovery_timeout`` seconds.
    - **Half-open**: after the timeout one request is allowed through. If it
      succeeds the circuit closes; if it fails the circuit reopens.
    """

    class CircuitBreakerOpen(Exception):
        """Raised when the circuit is open and the call is rejected."""

        pass

    def __init__(
        self,
        name: str,
        failure_threshold: int = 5,
        recovery_timeout: float = 60.0,
    ):
        self.name = name
        self.failure_threshold = failure_threshold
        self.recovery_timeout = recovery_timeout
        self._failure_count = 0
        self._state = "closed"
        self._last_failure_time: float = 0.0

    @property
    def state(self) -> str:
        if self._state == "open":
            if time.monotonic() - self._last_failure_time >= self.recovery_timeout:
                self._state = "half_open"
        return self._state

    def record_success(self) -> None:
        self._failure_count = 0
        self._state = "closed"

    def record_failure(self) -> None:
        self._failure_count += 1
        self._last_failure_time = time.monotonic()
        if self._failure_count >= self.failure_threshold:
            self._state = "open"
            logger.error(
                "Circuit breaker '%s' opened after %d failures",
                self.name,
                self._failure_count,
            )

    def allow_request(self) -> bool:
        state = self.state
        if state == "closed":
            return True
        if state == "half_open":
            return True  # allow one probe
        return False

    def __call__(self, func: Callable) -> Callable:
        """Use as a decorator on async functions."""

        @functools.wraps(func)
        async def wrapper(*args: Any, **kwargs: Any) -> Any:
            if not self.allow_request():
                raise self.CircuitBreakerOpen(
                    f"Circuit breaker '{self.name}' is open — call rejected"
                )
            try:
                result = await func(*args, **kwargs)
                self.record_success()
                return result
            except Exception:
                self.record_failure()
                raise

        return wrapper


# ── Pre-built circuit breakers for external services ───────────────────────

anthropic_breaker = CircuitBreaker("anthropic", failure_threshold=5, recovery_timeout=60)
adzuna_breaker = CircuitBreaker("adzuna", failure_threshold=5, recovery_timeout=60)
