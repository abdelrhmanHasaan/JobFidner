"""Resilience utilities — retry decorator and circuit breaker unit tests."""

from __future__ import annotations

import asyncio
import time

import pytest

from app.utils.resilience import CircuitBreaker, retry_with_backoff


# ── Retry with Backoff ────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_retry_success_on_first_try():
    """Function that succeeds immediately is called once."""
    call_count = 0

    @retry_with_backoff(max_retries=3, base_delay=0.01)
    async def always_succeeds():
        nonlocal call_count
        call_count += 1
        return "ok"

    result = await always_succeeds()
    assert result == "ok"
    assert call_count == 1


@pytest.mark.asyncio
async def test_retry_succeeds_on_second_attempt():
    """Function that fails once then succeeds is retried correctly."""
    call_count = 0

    @retry_with_backoff(max_retries=3, base_delay=0.01)
    async def fails_once():
        nonlocal call_count
        call_count += 1
        if call_count < 2:
            raise ValueError("First call fails")
        return "success"

    result = await fails_once()
    assert result == "success"
    assert call_count == 2


@pytest.mark.asyncio
async def test_retry_exhausts_all_attempts():
    """Function that always fails raises after max_retries exhausted."""
    call_count = 0

    @retry_with_backoff(max_retries=2, base_delay=0.01)
    async def always_fails():
        nonlocal call_count
        call_count += 1
        raise RuntimeError("Always fails")

    with pytest.raises(RuntimeError, match="Always fails"):
        await always_fails()

    assert call_count == 3  # 1 initial + 2 retries


@pytest.mark.asyncio
async def test_retry_only_catches_specified_exceptions():
    """Non-retryable exceptions propagate immediately without retry."""
    call_count = 0

    @retry_with_backoff(max_retries=3, base_delay=0.01, retryable_exceptions=(ValueError,))
    async def raises_type_error():
        nonlocal call_count
        call_count += 1
        raise TypeError("Not retryable")

    with pytest.raises(TypeError):
        await raises_type_error()

    assert call_count == 1  # No retries for TypeError


@pytest.mark.asyncio
async def test_retry_zero_retries():
    """With max_retries=0, fails immediately on first error."""
    call_count = 0

    @retry_with_backoff(max_retries=0, base_delay=0.01)
    async def fails():
        nonlocal call_count
        call_count += 1
        raise ValueError("Fail")

    with pytest.raises(ValueError):
        await fails()

    assert call_count == 1


# ── Circuit Breaker ───────────────────────────────────────────────────────

def test_circuit_starts_closed():
    cb = CircuitBreaker("test-cb", failure_threshold=3, recovery_timeout=10)
    assert cb.state == "closed"
    assert cb.allow_request() is True


def test_circuit_opens_after_threshold():
    cb = CircuitBreaker("test-cb", failure_threshold=3, recovery_timeout=60)
    cb.record_failure()
    cb.record_failure()
    assert cb.state == "closed"
    cb.record_failure()
    assert cb.state == "open"


def test_circuit_open_rejects_requests():
    cb = CircuitBreaker("test-cb", failure_threshold=1, recovery_timeout=60)
    cb.record_failure()
    assert cb.state == "open"
    assert cb.allow_request() is False


def test_circuit_closed_after_success():
    cb = CircuitBreaker("test-cb", failure_threshold=2, recovery_timeout=60)
    cb.record_failure()
    cb.record_failure()
    assert cb.state == "open"
    cb.record_success()
    assert cb.state == "closed"
    assert cb._failure_count == 0


def test_circuit_half_open_after_timeout():
    cb = CircuitBreaker("test-cb", failure_threshold=1, recovery_timeout=0.01)
    cb.record_failure()
    assert cb.state == "open"
    time.sleep(0.05)
    assert cb.state == "half_open"
    assert cb.allow_request() is True


def test_circuit_closes_from_half_open_on_success():
    cb = CircuitBreaker("test-cb", failure_threshold=1, recovery_timeout=0.01)
    cb.record_failure()
    time.sleep(0.05)
    assert cb.state == "half_open"
    cb.record_success()
    assert cb.state == "closed"


def test_circuit_reopens_from_half_open_on_failure():
    cb = CircuitBreaker("test-cb", failure_threshold=1, recovery_timeout=0.01)
    cb.record_failure()
    time.sleep(0.05)
    assert cb.state == "half_open"
    cb.record_failure()
    assert cb.state == "open"


@pytest.mark.asyncio
async def test_circuit_breaker_as_decorator_rejects_when_open():
    """Circuit breaker decorator raises CircuitBreakerOpen when open."""
    cb = CircuitBreaker("deco-cb", failure_threshold=1, recovery_timeout=60)
    cb.record_failure()  # force open

    @cb
    async def protected():
        return "ok"

    with pytest.raises(CircuitBreaker.CircuitBreakerOpen):
        await protected()


@pytest.mark.asyncio
async def test_circuit_breaker_as_decorator_records_failure():
    """Circuit breaker decorator records failure and opens circuit."""
    cb = CircuitBreaker("deco-cb2", failure_threshold=2, recovery_timeout=60)

    @cb
    async def fails():
        raise RuntimeError("broken")

    with pytest.raises(RuntimeError):
        await fails()
    with pytest.raises(RuntimeError):
        await fails()

    assert cb.state == "open"


@pytest.mark.asyncio
async def test_circuit_breaker_as_decorator_records_success():
    """Circuit breaker decorator records success and keeps circuit closed."""
    cb = CircuitBreaker("deco-cb3", failure_threshold=3, recovery_timeout=60)

    @cb
    async def works():
        return 42

    result = await works()
    assert result == 42
    assert cb.state == "closed"
