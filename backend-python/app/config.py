"""
Centralised application settings loaded from environment variables.

Uses Pydantic Settings so every value is validated at startup — a missing
required key or a wrong type surfaces immediately instead of at first use.
"""

from __future__ import annotations

from functools import lru_cache
from typing import Optional

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """All configuration knobs for the backend, sourced from env / .env file."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # ── Universal LLM Router ───────────────────────────────────────────────
    llm_model: str = "openrouter/meta-llama/llama-3.3-70b-instruct:free"

    # Provider API Keys
    anthropic_api_key: str = ""
    gemini_api_key: str = ""
    openai_api_key: str = ""
    nvidia_api_key: str = ""
    openrouter_api_key: str = ""

    # ── Adzuna ─────────────────────────────────────────────────────────────
    adzuna_app_id: str = ""
    adzuna_app_key: str = ""
    adzuna_country: str = "us"

    # ── Optional second job source ─────────────────────────────────────────
    jooble_api_key: str = ""

    # ── Database ───────────────────────────────────────────────────────────
    database_url: str = "sqlite+aiosqlite:///./dev.db"

    # ── Redis (optional — enables async tasks + distributed cache) ─────────
    redis_url: Optional[str] = None

    # ── Auth ───────────────────────────────────────────────────────────────
    jwt_secret: str = "dev-secret-change-me-in-production"
    jwt_algorithm: str = "HS256"
    jwt_expiry_minutes: int = 1440          # 24 h
    jwt_refresh_expiry_days: int = 30

    # ── Server ─────────────────────────────────────────────────────────────
    port: int = 4000
    cors_origins: str = "http://localhost:5173"

    # ── File storage ───────────────────────────────────────────────────────
    file_storage_backend: str = "local"     # local | s3 | gcs
    max_upload_size_mb: int = 10
    uploads_dir: str = "uploads"
    generated_dir: str = "generated"

    # S3 (conditional)
    s3_bucket: str = ""
    s3_region: str = "us-east-1"
    # GCS (conditional)
    gcs_bucket: str = ""

    # ── Cost management ────────────────────────────────────────────────────
    max_daily_tokens_per_user: int = 500_000

    # ── Observability ──────────────────────────────────────────────────────
    log_level: str = "INFO"
    sentry_dsn: Optional[str] = None

    # ── Data retention ─────────────────────────────────────────────────────
    generated_file_ttl_days: int = 30
    inactive_session_ttl_days: int = 90

    # ── Derived helpers ────────────────────────────────────────────────────
    @property
    def cors_origin_list(self) -> list[str]:
        """Parse the comma-separated CORS_ORIGINS string."""
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def max_upload_bytes(self) -> int:
        return self.max_upload_size_mb * 1024 * 1024


@lru_cache
def get_settings() -> Settings:
    """Singleton accessor — reads env only once per process."""
    return Settings()
