"""
FastAPI application entry point — assembles all routers, middleware,
exception handlers, and lifespan hooks.
"""

from __future__ import annotations

import logging
import os
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded

from app.config import get_settings
from app.database import Base, engine
from app.middleware.error_handler import register_exception_handlers
from app.middleware.logging_middleware import LoggingMiddleware, configure_logging
from app.middleware.rate_limiter import limiter
from app.middleware.request_id import RequestIdMiddleware
from app.routers import admin, auth, chat, cv, email, health, jobs
from app.services.cv_generator import GENERATED_DIR

settings = get_settings()
logger = logging.getLogger(__name__)


# ── Lifespan ───────────────────────────────────────────────────────────────


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Startup / shutdown hooks."""
    configure_logging()
    logger.info("Starting CV & Job Assistant backend")

    # Create tables (dev convenience — production uses Alembic migrations)
    async with engine.begin() as conn:
        # Import all models so they register with Base.metadata
        import app.models  # noqa: F401

        await conn.run_sync(Base.metadata.create_all)

    # Sentry (optional)
    if settings.sentry_dsn:
        try:
            import sentry_sdk

            sentry_sdk.init(dsn=settings.sentry_dsn, traces_sample_rate=0.1)
            logger.info("Sentry initialized")
        except ImportError:
            logger.warning("sentry-sdk not installed, skipping Sentry init")

    yield

    logger.info("Shutting down CV & Job Assistant backend")


# ── App factory ────────────────────────────────────────────────────────────


def create_app() -> FastAPI:
    app = FastAPI(
        title="CV & Job Assistant API",
        description=(
            "Upload your CV → answer clarifying questions → search real job listings "
            "scored against your CV → regenerate a tailored CV → get a drafted "
            "application email you review and send yourself."
        ),
        version="1.0.0",
        docs_url="/docs",
        redoc_url="/redoc",
        lifespan=lifespan,
    )

    # ── Rate limiter ──────────────────────────────────────────────────
    app.state.limiter = limiter
    app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

    # ── Middleware (order matters — outermost first) ───────────────────
    app.add_middleware(LoggingMiddleware)
    app.add_middleware(RequestIdMiddleware)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # ── Exception handlers ────────────────────────────────────────────
    register_exception_handlers(app)

    # ── Routers ───────────────────────────────────────────────────────
    app.include_router(auth.router)
    app.include_router(cv.router)
    app.include_router(jobs.router)
    app.include_router(email.router)
    app.include_router(health.router)
    app.include_router(admin.router)
    app.include_router(chat.router)

    @app.get("/", tags=["root"], include_in_schema=False)
    async def root():
        from fastapi.responses import RedirectResponse

        return RedirectResponse(url="/docs")

    # ── File download endpoint ────────────────────────────────────────
    @app.get("/api/download/{filename}", tags=["downloads"])
    async def download_file(filename: str):
        """Download a generated tailored CV file."""
        # Prevent path traversal
        safe_name = os.path.basename(filename)
        filepath = os.path.join(GENERATED_DIR, safe_name)

        if not os.path.exists(filepath):
            return JSONResponse(
                status_code=404,
                content={"error": {"code": "FILE_NOT_FOUND", "message": "File not found."}},
            )

        return FileResponse(
            filepath,
            media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            filename=safe_name,
        )

    return app


# ── Module-level app instance (used by uvicorn) ───────────────────────────

app = create_app()
