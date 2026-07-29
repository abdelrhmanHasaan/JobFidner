"""
Global error handler — catches unhandled exceptions and returns structured
JSON errors with the request_id for traceability.
"""

from __future__ import annotations

import logging

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from app.services.llm_router import TokenBudgetExceeded
from app.utils.resilience import CircuitBreaker

logger = logging.getLogger(__name__)


def register_exception_handlers(app: FastAPI) -> None:
    """Register global exception handlers on the FastAPI app."""

    @app.exception_handler(TokenBudgetExceeded)
    async def token_budget_handler(request: Request, exc: TokenBudgetExceeded):
        request_id = getattr(request.state, "request_id", None)
        return JSONResponse(
            status_code=429,
            content={
                "error": {
                    "code": "TOKEN_BUDGET_EXCEEDED",
                    "message": str(exc),
                    "request_id": request_id,
                }
            },
        )

    @app.exception_handler(CircuitBreaker.CircuitBreakerOpen)
    async def circuit_breaker_handler(request: Request, exc: CircuitBreaker.CircuitBreakerOpen):
        request_id = getattr(request.state, "request_id", None)
        # Determine which service is down from the message
        msg = str(exc).lower()
        if "anthropic" in msg:
            code = "ANTHROPIC_UNAVAILABLE"
            message = "AI service temporarily unavailable. Please retry in a moment."
        elif "adzuna" in msg:
            code = "ADZUNA_UNAVAILABLE"
            message = "Job search service temporarily unavailable. Please retry in a moment."
        else:
            code = "SERVICE_UNAVAILABLE"
            message = "An external service is temporarily unavailable."

        return JSONResponse(
            status_code=503,
            content={
                "error": {
                    "code": code,
                    "message": message,
                    "request_id": request_id,
                }
            },
        )

    @app.exception_handler(ValueError)
    async def value_error_handler(request: Request, exc: ValueError):
        request_id = getattr(request.state, "request_id", None)
        return JSONResponse(
            status_code=422,
            content={
                "error": {
                    "code": "VALIDATION_ERROR",
                    "message": str(exc),
                    "request_id": request_id,
                }
            },
        )

    @app.exception_handler(Exception)
    async def generic_error_handler(request: Request, exc: Exception):
        request_id = getattr(request.state, "request_id", None)
        logger.exception("Unhandled exception [request_id=%s]", request_id)
        return JSONResponse(
            status_code=500,
            content={
                "error": {
                    "code": "INTERNAL_ERROR",
                    "message": f"Something went wrong. Reference: {request_id}",
                    "request_id": request_id,
                }
            },
        )
