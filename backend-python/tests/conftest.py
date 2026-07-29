"""
Shared test fixtures — test DB, test client, mock services, auth helpers.
"""

from __future__ import annotations

import asyncio
from typing import AsyncGenerator

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.database import Base, get_db
from app.main import create_app
from app.auth.security import create_access_token, hash_password
from app.models.user import User

# ── In-memory test database ───────────────────────────────────────────────

TEST_DB_URL = "sqlite+aiosqlite:///:memory:"

test_engine = create_async_engine(TEST_DB_URL, echo=False)
test_session_factory = async_sessionmaker(
    test_engine, class_=AsyncSession, expire_on_commit=False
)


@pytest_asyncio.fixture
async def db_session() -> AsyncGenerator[AsyncSession, None]:
    """Create all tables, yield a session, then drop everything."""
    async with test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    async with test_session_factory() as session:
        yield session

    async with test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)


from app.middleware.rate_limiter import limiter

@pytest_asyncio.fixture
async def client(db_session: AsyncSession) -> AsyncGenerator[AsyncClient, None]:
    """
    Async test client that overrides the DB dependency with the test session.
    """
    app = create_app()
    limiter._storage.reset()

    async def _override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = _override_get_db

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac

    app.dependency_overrides.clear()


# ── Auth helpers ──────────────────────────────────────────────────────────

@pytest_asyncio.fixture
async def test_user(db_session: AsyncSession) -> User:
    """Create and return a test user."""
    user = User(
        email="test@example.com",
        hashed_password=hash_password("testpassword123"),
        consent_llm_processing=True,
    )
    db_session.add(user)
    await db_session.commit()
    return user


@pytest_asyncio.fixture
async def auth_headers(test_user: User) -> dict:
    """Return Authorization headers for the test user."""
    token = create_access_token(test_user.id)
    return {"Authorization": f"Bearer {token}"}


# ── Mock data ─────────────────────────────────────────────────────────────

MOCK_CV_DATA = {
    "fullName": "Jane Doe",
    "email": "jane@example.com",
    "phone": "+1-555-0100",
    "location": "San Francisco, CA",
    "headline": "Senior Software Engineer",
    "summary": "Experienced full-stack engineer with 8 years of experience.",
    "skills": ["Python", "React", "PostgreSQL", "AWS", "Docker"],
    "experience": [
        {
            "title": "Senior Engineer",
            "company": "TechCorp",
            "startDate": "2020-01",
            "endDate": "Present",
            "bullets": ["Led team of 5", "Built microservices architecture"],
        }
    ],
    "education": [
        {"degree": "BS Computer Science", "institution": "MIT", "year": "2016"}
    ],
    "certifications": ["AWS Solutions Architect"],
    "languages": ["English", "Spanish"],
}

MOCK_CLAUDE_EXTRACTION = {
    "cvData": MOCK_CV_DATA,
    "clarifyingQuestions": [
        {
            "id": "q1",
            "question": "What type of role are you looking for?",
            "type": "single_select",
            "options": ["Full-time", "Contract", "Part-time"],
        }
    ],
}

MOCK_JOB = {
    "id": "12345",
    "title": "Senior Python Developer",
    "company": "StartupCo",
    "location": "Remote",
    "description": "We need an experienced Python developer...",
    "url": "https://example.com/job/12345",
    "salaryMin": 120000,
    "salaryMax": 160000,
    "source": "adzuna",
    "postedAt": "2026-07-01",
}

MOCK_SCORED_JOB = {
    **MOCK_JOB,
    "matchScore": 85,
    "matchReason": "Strong Python and cloud experience match.",
    "missingKeywords": ["Kubernetes"],
}
