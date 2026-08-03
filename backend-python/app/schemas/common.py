"""Shared error and utility schemas used across all endpoints."""

from __future__ import annotations

from pydantic import BaseModel


class ErrorDetail(BaseModel):
    """Structured error body returned by every failed request."""

    code: str
    message: str
    request_id: str | None = None


class ErrorResponse(BaseModel):
    """Top-level error wrapper."""

    error: ErrorDetail


class TaskStatusResponse(BaseModel):
    """Returned when a long-running task is in progress."""

    task_id: str
    status: str  # "pending" | "completed" | "failed"
    result: dict | None = None
    error: str | None = None


class HealthCheck(BaseModel):
    """Response from the /api/health endpoint."""

    status: str  # "healthy" | "degraded" | "unhealthy"
    checks: dict
