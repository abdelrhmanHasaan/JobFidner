# CV & Job Assistant — Backend Developer Documentation

> **Audience**: Engineers joining the project. Read this top-to-bottom to
> understand, set up, extend, and operate the Python/FastAPI backend.

---

## Table of Contents

1. [Quick Start & Onboarding](#1-quick-start--onboarding)
2. [Architecture Overview](#2-architecture-overview)
3. [Full API Reference](#3-full-api-reference)
4. [Database Schema & ERD](#4-database-schema--erd)
5. [Authentication & Authorization](#5-authentication--authorization)
6. [Configuration & Environment Variables](#6-configuration--environment-variables)
7. [Services & Business Logic](#7-services--business-logic)
8. [Background Tasks & Celery](#8-background-tasks--celery)
9. [Error Handling & Error Code Catalog](#9-error-handling--error-code-catalog)
10. [Security Architecture](#10-security-architecture)
11. [Testing Guide](#11-testing-guide)
12. [Deployment Guide & Runbook](#12-deployment-guide--runbook)
13. [How-To Guides](#13-how-to-guides)

---

## 1. Quick Start & Onboarding

### Prerequisites

| Requirement | Version | Notes |
|---|---|---|
| Python | 3.11+ | 3.12/3.13 also work |
| pip | latest | or `uv` for faster installs |
| Redis | 7+ | **Optional** for local dev (enables async tasks + caching) |
| Docker | 24+ | **Optional** for the full prod-like stack |

### Setup in 5 minutes

```bash
# 1. Clone and enter the project
cd JobFinder/backend-python

# 2. Create a virtual environment
python -m venv venv
# Windows:
venv\Scripts\activate
# macOS/Linux:
source venv/bin/activate

# 3. Install dependencies
pip install -r requirements.txt

# 4. Configure environment
cp .env.example .env
# Edit .env — at minimum set:
#   ANTHROPIC_API_KEY=sk-ant-...
#   ADZUNA_APP_ID=...
#   ADZUNA_APP_KEY=...

# 5. Start the server (auto-creates SQLite DB + tables)
uvicorn app.main:app --port 4000 --reload
```

The API is now running at **http://localhost:4000**.

- Swagger docs: http://localhost:4000/docs
- ReDoc: http://localhost:4000/redoc
- Health check: http://localhost:4000/api/health

### Running with the frontend

The React frontend (in `frontend/`) proxies `/api` calls to `localhost:4000` via Vite's dev proxy — no config changes needed:

```bash
# In a separate terminal:
cd frontend
npm install
npm run dev
# Open http://localhost:5173
```

### Running with Docker (full stack)

```bash
cd backend-python
docker compose up --build
# → app on :4000, Postgres on :5432, Redis on :6379
```

---

## 2. Architecture Overview

### System diagram

```mermaid
flowchart TD
    Browser["React Frontend\n:5173"] -->|"/api/*"| FastAPI["FastAPI Backend\n:4000"]
    FastAPI --> Claude["Anthropic Claude API"]
    FastAPI --> Adzuna["Adzuna Job Search API"]
    FastAPI --> DB["PostgreSQL / SQLite"]
    FastAPI --> Redis["Redis\n(cache + task broker)"]
    Redis --> Celery["Celery Worker\n(background tasks)"]
    Celery --> Claude
    Celery --> DB
```

### Request lifecycle

```mermaid
sequenceDiagram
    participant U as User (browser)
    participant F as Frontend (React)
    participant B as Backend (FastAPI)
    participant C as Claude API
    participant J as Adzuna API
    participant DB as Database

    U->>F: Drop CV file
    F->>B: POST /api/cv/upload
    B->>B: Validate file (size, magic bytes)
    B->>B: Parse PDF/DOCX → raw text + template
    B->>C: Extract structured CV + clarifying Qs
    C-->>B: JSON (cvData, clarifyingQuestions)
    B->>DB: Persist CV record
    B-->>F: cv_id, cvData, clarifyingQuestions

    F->>U: Show clarifying questions
    U->>F: Answer / skip
    F->>B: POST /api/cv/clarify
    B->>DB: Merge answers into preferences
    B-->>F: merged cvData

    U->>F: Set filters, click "Search jobs"
    F->>B: POST /api/jobs/search
    B->>B: Check cache for identical query
    B->>J: GET /jobs/{country}/search
    J-->>B: raw listings
    B->>C: Score listings vs cvData
    C-->>B: match scores + reasons
    B->>DB: Persist search results
    B-->>F: ranked jobs + attribution

    U->>F: Click "Tailor CV" on a job
    F->>B: POST /api/cv/{cv_id}/tailor
    B->>B: Check idempotency (cached result?)
    B->>B: Generate .docx via python-docx
    B->>DB: Record generated file
    B-->>F: downloadUrl

    U->>F: Click "Draft email" on a job
    F->>B: POST /api/email/draft
    B->>C: Draft subject + body
    C-->>B: draft JSON
    B-->>F: draft (shown for copy / mailto only)
```

### Directory structure

```
backend-python/
├── app/
│   ├── main.py              # FastAPI app factory, lifespan, middleware mount
│   ├── config.py            # Pydantic Settings — all env vars validated at startup
│   ├── database.py          # SQLAlchemy async engine + session dependency
│   │
│   ├── models/              # ORM models (one file per table)
│   │   ├── user.py          # users table
│   │   ├── cv.py            # cvs table
│   │   ├── job_search.py    # job_searches table
│   │   ├── generated_file.py # generated_files table
│   │   └── token_usage.py   # token_usage table (cost tracking)
│   │
│   ├── schemas/             # Pydantic request/response models
│   │   ├── auth.py          # Register, Login, Token, Profile
│   │   ├── cv.py            # Upload, Clarify, Edit, Tailor
│   │   ├── jobs.py          # Search request/response
│   │   ├── email.py         # Draft request/response
│   │   └── common.py        # Error, HealthCheck, TaskStatus
│   │
│   ├── routers/             # API routes (one file per domain)
│   │   ├── auth.py          # /api/auth/*
│   │   ├── cv.py            # /api/cv/*
│   │   ├── jobs.py          # /api/jobs/*
│   │   ├── email.py         # /api/email/*
│   │   ├── health.py        # /api/health
│   │   └── admin.py         # /api/admin/*
│   │
│   ├── services/            # Business logic (each wraps an external API or algorithm)
│   │   ├── claude_client.py # Anthropic SDK + retry + circuit breaker + token tracking
│   │   ├── cv_parser.py     # pdfplumber / mammoth
│   │   ├── cv_extractor.py  # Claude extraction prompt
│   │   ├── cv_generator.py  # python-docx builder
│   │   ├── job_search.py    # Adzuna HTTP client
│   │   ├── matcher.py       # Claude scoring prompt
│   │   ├── email_drafter.py # Claude email prompt
│   │   └── file_storage.py  # local disk / S3 / GCS abstraction
│   │
│   ├── auth/                # Auth infrastructure
│   │   ├── security.py      # JWT + bcrypt
│   │   └── dependencies.py  # get_current_user FastAPI dependency
│   │
│   ├── middleware/           # Cross-cutting concerns
│   │   ├── request_id.py    # X-Request-ID generation/propagation
│   │   ├── logging_middleware.py # structlog JSON request logging
│   │   ├── error_handler.py # Global exception → structured JSON
│   │   └── rate_limiter.py  # slowapi per-user/IP rate limiting
│   │
│   ├── tasks/               # Background processing
│   │   ├── celery_app.py    # Celery config (optional Redis)
│   │   └── cleanup.py       # Scheduled file/data cleanup
│   │
│   └── utils/               # Shared utilities
│       ├── resilience.py    # Retry decorator + CircuitBreaker class
│       ├── cache.py         # TTL cache (Redis or in-memory fallback)
│       ├── file_validation.py # Magic byte + size validation
│       └── prompt_guard.py  # Prompt injection sanitisation
│
├── tests/                   # pytest test suite
├── alembic/                 # DB migration scripts
├── requirements.txt         # Production deps
├── requirements-dev.txt     # Dev/test deps
├── .env.example             # All env vars documented
├── Dockerfile               # Production container
└── docker-compose.yml       # Full stack (app + Postgres + Redis + Celery)
```

---

## 3. Full API Reference

### Auth

#### `POST /api/auth/register`
Create a new user account.

**Auth required**: No

**Request body**:
```json
{
  "email": "user@example.com",
  "password": "securepass123",
  "consent_llm_processing": true
}
```

**Response** `201`:
```json
{
  "access_token": "eyJ...",
  "refresh_token": "eyJ...",
  "token_type": "bearer"
}
```

**Errors**: `409 AUTH_EMAIL_EXISTS`, `422 Validation Error`

**Rate limit**: 20/hour

**cURL**:
```bash
curl -X POST http://localhost:4000/api/auth/register \
  -H "Content-Type: application/json" \
  -d '{"email":"user@example.com","password":"securepass123","consent_llm_processing":true}'
```

---

#### `POST /api/auth/login`
Authenticate and get tokens.

**Auth required**: No

**Request body**:
```json
{
  "email": "user@example.com",
  "password": "securepass123"
}
```

**Response** `200`: Same as register.

**Errors**: `401 AUTH_INVALID_CREDENTIALS`

**cURL**:
```bash
curl -X POST http://localhost:4000/api/auth/login \
  -H "Content-Type: application/json" \
  -d '{"email":"user@example.com","password":"securepass123"}'
```

---

#### `POST /api/auth/refresh`
Get a new access token using a refresh token.

**Request body**:
```json
{ "refresh_token": "eyJ..." }
```

**Response** `200`: New access + refresh token pair.

---

#### `GET /api/auth/me`
Get current user profile.

**Auth required**: Yes (`Authorization: Bearer <token>`)

**Response** `200`:
```json
{
  "id": "uuid",
  "email": "user@example.com",
  "consent_llm_processing": true,
  "created_at": "2026-07-28T05:00:00Z",
  "last_active": "2026-07-28T05:00:00Z"
}
```

**cURL**:
```bash
curl http://localhost:4000/api/auth/me \
  -H "Authorization: Bearer <access_token>"
```

---

#### `GET /api/auth/me/data-export`
GDPR data export — returns all data associated with the user.

**Auth required**: Yes

**Response** `200`: JSON with user info, CVs, searches, generated files.

---

#### `DELETE /api/auth/me`
GDPR deletion — permanently delete account and all associated data.

**Auth required**: Yes

**Response**: `204 No Content`

---

### CV

#### `POST /api/cv/upload`
Upload a CV file (.pdf or .docx) → parse → extract → return structured data.

**Auth required**: Yes

**Rate limit**: 10/hour

**Request**: `multipart/form-data` with field `cv` (file)

**Response** `201`:
```json
{
  "cv_id": "uuid",
  "cvData": {
    "fullName": "Jane Doe",
    "email": "jane@example.com",
    "skills": ["Python", "React"],
    "experience": [...],
    "education": [...]
  },
  "template": { "hasTemplate": false, "sections": [], "reason": "..." },
  "clarifyingQuestions": [
    { "id": "q1", "question": "...", "type": "single_select", "options": ["..."] }
  ]
}
```

**Errors**: `413 CV_FILE_TOO_LARGE`, `422 CV_INVALID_FILE_TYPE`, `422 CV_MAGIC_BYTES_MISMATCH`, `429 TOKEN_BUDGET_EXCEEDED`

**cURL**:
```bash
curl -X POST http://localhost:4000/api/cv/upload \
  -H "Authorization: Bearer <token>" \
  -F "cv=@resume.pdf"
```

---

#### `POST /api/cv/clarify`
Submit answers to clarifying questions.

**Auth required**: Yes

**Request body**:
```json
{
  "cv_id": "uuid",
  "answers": { "q1": "Full-time", "q2": "Remote only" }
}
```

**Response** `200`: `{ "cvData": {...} }` with merged preferences.

---

#### `GET /api/cv/{cv_id}`
Retrieve existing CV data.

**Auth required**: Yes (ownership enforced)

**Response** `200`: Same shape as upload response.

**Errors**: `404 CV_NOT_FOUND`, `403 AUTH_UNAUTHORIZED`

---

#### `PUT /api/cv/{cv_id}`
Manual edits to extracted CV data.

**Auth required**: Yes (ownership enforced)

**Request body**:
```json
{ "cvData": { "fullName": "Jane Smith", "skills": ["Python", "Go"] } }
```

---

#### `POST /api/cv/{cv_id}/tailor`
Generate a tailored .docx CV for a specific job.

**Auth required**: Yes

**Rate limit**: 20/hour

**Request body**:
```json
{ "jobId": "12345" }
```

**Response** `200`:
```json
{
  "filename": "cv-uuid-senior-python-dev-1722100000.docx",
  "downloadUrl": "/api/download/cv-uuid-senior-python-dev-1722100000.docx"
}
```

**Idempotent**: Same cv_id + jobId returns the cached file without regenerating.

---

### Jobs

#### `POST /api/jobs/search`
Search for jobs and score them against the user's CV.

**Auth required**: Yes

**Rate limit**: 30/hour

**Request body**:
```json
{
  "cv_id": "uuid",
  "location": "San Francisco",
  "remoteOnly": false,
  "keywordsOverride": "python developer"
}
```

**Response** `200`:
```json
{
  "jobs": [
    {
      "id": "12345",
      "title": "Senior Python Developer",
      "company": "StartupCo",
      "location": "Remote",
      "matchScore": 85,
      "matchReason": "Strong Python experience...",
      "missingKeywords": ["Kubernetes"],
      "url": "https://...",
      "source": "adzuna"
    }
  ],
  "attribution": "Powered by Adzuna"
}
```

**Caching**: Identical queries within 15 minutes return cached results.

**Errors**: `404 CV_NOT_FOUND`, `429 TOKEN_BUDGET_EXCEEDED`, `503 ADZUNA_UNAVAILABLE`, `503 ANTHROPIC_UNAVAILABLE`

---

### Email

#### `POST /api/email/draft`
Draft an application email for a specific job.

**Auth required**: Yes

**Rate limit**: 20/hour

**Request body**:
```json
{
  "cv_id": "uuid",
  "jobId": "12345"
}
```

**Response** `200`:
```json
{
  "draft": {
    "subject": "Application: Senior Python Developer at StartupCo",
    "body": "Hi hiring team, ..."
  },
  "job": { "title": "Senior Python Developer", "company": "StartupCo" }
}
```

**Idempotent**: Same cv_id + jobId returns cached draft.

---

### Downloads

#### `GET /api/download/{filename}`
Download a generated tailored CV file.

**Response**: `.docx` file download.

**Errors**: `404 FILE_NOT_FOUND`

---

### Health & Admin

#### `GET /api/health`
Deep health check — reports status of DB, Redis, circuit breakers.

**Response** `200`:
```json
{
  "status": "healthy",
  "checks": {
    "database": { "status": "ok" },
    "redis": { "status": "ok" },
    "anthropic": { "status": "ok", "circuit_state": "closed" },
    "adzuna": { "status": "ok", "circuit_state": "closed" }
  }
}
```

#### `GET /api/admin/metrics`
Internal metrics — user counts, token usage, circuit breaker states.

---

## 4. Database Schema & ERD

```mermaid
erDiagram
    users ||--o{ cvs : "has"
    users ||--o{ job_searches : "performs"
    users ||--o{ generated_files : "generates"
    users ||--o{ token_usage : "consumes"
    cvs ||--o{ job_searches : "searched against"
    cvs ||--o{ generated_files : "generates from"

    users {
        string id PK
        string email UK
        string hashed_password
        bool consent_llm_processing
        datetime consent_given_at
        datetime created_at
        datetime last_active
    }

    cvs {
        string id PK
        string user_id FK
        text raw_text
        string original_filename
        string storage_path
        text template_json
        text cv_data_json
        text preferences_json
        text clarifying_questions_json
        datetime created_at
    }

    job_searches {
        string id PK
        string user_id FK
        string cv_id FK
        string query_hash
        string keywords
        string location
        text results_json
        datetime created_at
    }

    generated_files {
        string id PK
        string user_id FK
        string cv_id FK
        string job_id
        string file_type
        string storage_path
        string idempotency_key UK
        datetime created_at
        datetime expires_at
    }

    token_usage {
        string id PK
        string user_id FK
        date usage_date
        int input_tokens
        int output_tokens
        int total_tokens
        datetime updated_at
    }
```

### Running migrations

```bash
# Create a new migration after model changes:
alembic revision --autogenerate -m "add_new_column"

# Apply all pending migrations:
alembic upgrade head

# Rollback one migration:
alembic downgrade -1
```

---

## 5. Authentication & Authorization

### JWT flow

```mermaid
sequenceDiagram
    participant Client
    participant Backend
    participant DB

    Client->>Backend: POST /api/auth/register {email, password}
    Backend->>DB: Create user (hashed password)
    Backend-->>Client: {access_token, refresh_token}

    Client->>Backend: GET /api/cv/upload (Authorization: Bearer <access_token>)
    Backend->>Backend: Decode JWT → user_id
    Backend->>DB: SELECT user WHERE id = user_id
    Backend-->>Client: CV data

    Note over Client,Backend: Access token expires (24h default)

    Client->>Backend: POST /api/auth/refresh {refresh_token}
    Backend-->>Client: {new access_token, new refresh_token}
```

### Token structure

```json
{
  "sub": "user-uuid",
  "exp": 1722100000,
  "type": "access"
}
```

### How `get_current_user` works

Every protected route includes `user: User = Depends(get_current_user)`:

1. Extracts the `Authorization: Bearer <token>` header
2. Decodes and validates the JWT (signature, expiry, type="access")
3. Looks up the user in the DB by `sub` claim
4. Returns the `User` ORM object (or raises `401`)

### Adding a new protected route

```python
from app.auth.dependencies import get_current_user
from app.models.user import User

@router.get("/my-endpoint")
async def my_endpoint(user: User = Depends(get_current_user)):
    # user is guaranteed to be authenticated
    return {"user_id": user.id}
```

### Adding role-based access (future)

Add a `role` column to `User`, then create a dependency:

```python
def require_role(role: str):
    async def check(user: User = Depends(get_current_user)):
        if user.role != role:
            raise HTTPException(403)
        return user
    return check

# Usage:
@router.get("/admin-only")
async def admin_only(user: User = Depends(require_role("admin"))):
    ...
```

---

## 6. Configuration & Environment Variables

All configuration is centralised in `app/config.py` using Pydantic Settings.
Every value is validated at startup — a missing required key or wrong type
surfaces immediately.

| Variable | Required | Default | Description |
|---|---|---|---|
| `ANTHROPIC_API_KEY` | ✅ | `""` | Anthropic API key for Claude |
| `ANTHROPIC_MODEL` | — | `claude-sonnet-4-6` | Claude model to use |
| `ADZUNA_APP_ID` | ✅ | `""` | Adzuna app ID |
| `ADZUNA_APP_KEY` | ✅ | `""` | Adzuna app key |
| `ADZUNA_COUNTRY` | — | `us` | 2-letter country code |
| `DATABASE_URL` | — | `sqlite+aiosqlite:///./dev.db` | SQLAlchemy connection string |
| `REDIS_URL` | — | `None` | Redis URL (enables async tasks + caching) |
| `JWT_SECRET` | ✅ prod | `dev-secret-change-me` | HMAC signing key for JWTs |
| `JWT_EXPIRY_MINUTES` | — | `1440` | Access token lifetime (24h) |
| `JWT_REFRESH_EXPIRY_DAYS` | — | `30` | Refresh token lifetime |
| `PORT` | — | `4000` | Server port |
| `CORS_ORIGINS` | — | `http://localhost:5173` | Comma-separated allowed origins |
| `FILE_STORAGE_BACKEND` | — | `local` | `local` / `s3` / `gcs` |
| `MAX_UPLOAD_SIZE_MB` | — | `10` | Max CV file size |
| `MAX_DAILY_TOKENS_PER_USER` | — | `500000` | Daily Anthropic token cap |
| `LOG_LEVEL` | — | `INFO` | Logging level |
| `SENTRY_DSN` | — | `None` | Sentry error tracking DSN |
| `GENERATED_FILE_TTL_DAYS` | — | `30` | Auto-delete generated files after N days |
| `INACTIVE_SESSION_TTL_DAYS` | — | `90` | Flag inactive users after N days |

---

## 7. Services & Business Logic

### `claude_client.py`
**What**: Wraps the Anthropic Python SDK for all LLM calls.
**Public functions**:
- `ask_for_json(system_prompt, user_prompt, max_tokens, user_id, db) → dict`
- `ask_for_text(system_prompt, user_prompt, max_tokens, user_id, db) → str`
- `check_token_budget(user_id, db) → None | raises TokenBudgetExceeded`
- `record_token_usage(user_id, input_tokens, output_tokens, db) → None`

**Resilience**: 3 retries with exponential backoff + circuit breaker (opens after 5 consecutive failures, recovers after 60s).

**Extending**: To change the model, set `ANTHROPIC_MODEL` in `.env`.

### `cv_parser.py`
**What**: Extracts raw text from PDF (pdfplumber) and DOCX (mammoth). For DOCX, also detects section headings for template reuse.
**Public function**: `parse_cv_file(content: bytes, filename: str) → dict`

### `cv_extractor.py`
**What**: Sends raw CV text to Claude for structured JSON extraction + clarifying questions.
**Public function**: `extract_cv_data(raw_text, user_id, db) → dict`
**Prompt injection guard**: User text wrapped in `<candidate_cv>` XML tags.

### `cv_generator.py`
**What**: Builds a tailored `.docx` file using python-docx, following the detected template sections.
**Public function**: `generate_cv_docx(cv_data, template, cv_id, job_title) → {"filename", "filepath"}`

### `job_search.py`
**What**: Queries the Adzuna API for job listings.
**Public function**: `search_jobs(keywords, location, remote_only, page, results_per_page) → list[dict]`
**Extending**: To add Jooble or USAJobs, write a `_search_<provider>()` function returning the same shape and call it from `search_jobs()`.

### `matcher.py`
**What**: Claude scores each job 0-100 against CV data.
**Public function**: `score_jobs(cv_data, jobs, user_id, db) → list[dict]`

### `email_drafter.py`
**What**: Claude drafts a concise application email.
**Public function**: `draft_email(cv_data, job, user_id, db) → {"subject", "body"}`

### `file_storage.py`
**What**: Abstraction over local disk / S3 / GCS file storage.
**Public functions**: `save_upload()`, `get_generated_path()`, `delete_file()`
**Extending**: Implement `_save_s3()` or `_save_gcs()` with the respective SDK.

---

## 8. Background Tasks & Celery

### When tasks run async vs. sync

| `REDIS_URL` set? | Behavior |
|---|---|
| ✅ Yes | Celery workers process LLM calls off the HTTP thread. Endpoints return `task_id` + polling URL. |
| ❌ No | All processing runs synchronously in the request handler. Simpler but blocks the worker. |

### Adding a new Celery task

```python
# In app/tasks/my_task.py
from app.tasks.celery_app import celery_app

@celery_app.task(bind=True, max_retries=3)
def my_background_task(self, arg1, arg2):
    # do work
    return result
```

### Celery beat schedule (cleanup)

The cleanup task runs on a schedule via Celery beat:

```bash
celery -A app.tasks.celery_app beat --loglevel=info
```

### Monitoring with Flower

```bash
pip install flower
celery -A app.tasks.celery_app flower --port=5555
# Open http://localhost:5555
```

---

## 9. Error Handling & Error Code Catalog

Every error returns a structured JSON body:

```json
{
  "error": {
    "code": "ERROR_CODE",
    "message": "Human-readable message.",
    "request_id": "uuid"
  }
}
```

### Full error code table

| Code | HTTP | When | User-facing message |
|---|---|---|---|
| `AUTH_EMAIL_EXISTS` | 409 | Registration with existing email | "An account with this email already exists." |
| `AUTH_INVALID_CREDENTIALS` | 401 | Wrong email/password | "Invalid email or password." |
| `AUTH_TOKEN_MISSING` | 401 | No Authorization header | "Authentication required." |
| `AUTH_TOKEN_EXPIRED` | 401 | JWT expired or invalid | "Session expired. Please log in again." |
| `AUTH_USER_NOT_FOUND` | 401 | Token references deleted user | "User no longer exists." |
| `AUTH_UNAUTHORIZED` | 403 | Accessing another user's resource | "You don't have access to this resource." |
| `CV_NOT_FOUND` | 404 | Invalid cv_id | "CV not found." |
| `CV_INVALID_FILE_TYPE` | 422 | Not PDF/DOCX | "Unsupported file type. Upload .pdf or .docx." |
| `CV_FILE_TOO_LARGE` | 413 | Over size limit | "File exceeds the 10 MB limit." |
| `CV_MAGIC_BYTES_MISMATCH` | 422 | Extension ≠ content | "File content doesn't match its extension." |
| `CV_EMPTY_FILE` | 422 | 0-byte upload | "Uploaded file is empty." |
| `JOB_NOT_FOUND` | 404 | jobId not in results | "Job not found in search results." |
| `RATE_LIMIT_EXCEEDED` | 429 | Too many requests | "Rate limit exceeded. Try again in X seconds." |
| `ANTHROPIC_UNAVAILABLE` | 503 | Claude down / circuit open | "AI service temporarily unavailable." |
| `ADZUNA_UNAVAILABLE` | 503 | Adzuna down / circuit open | "Job search service temporarily unavailable." |
| `TOKEN_BUDGET_EXCEEDED` | 429 | Daily token cap hit | "Daily usage limit reached. Resets at midnight UTC." |
| `VALIDATION_ERROR` | 422 | Invalid request data | Specific validation message |
| `FILE_NOT_FOUND` | 404 | Generated file missing | "File not found." |
| `INTERNAL_ERROR` | 500 | Unhandled exception | "Something went wrong. Reference: {request_id}" |

---

## 10. Security Architecture

### File upload validation pipeline

```mermaid
flowchart LR
    A[Upload received] --> B{Extension\nin whitelist?}
    B -->|No| X1[422 CV_INVALID_FILE_TYPE]
    B -->|Yes| C{File size\n≤ limit?}
    C -->|No| X2[413 CV_FILE_TOO_LARGE]
    C -->|Yes| D{File empty?}
    D -->|Yes| X3[422 CV_EMPTY_FILE]
    D -->|No| E{Magic bytes\nmatch extension?}
    E -->|No| X4[422 CV_MAGIC_BYTES_MISMATCH]
    E -->|Yes| F[Accept file ✓]
```

### Rate limits per endpoint

| Endpoint | Limit | Key |
|---|---|---|
| `POST /api/auth/register` | 20/hour | IP |
| `POST /api/auth/login` | 20/hour | IP |
| `POST /api/cv/upload` | 10/hour | User ID |
| `POST /api/cv/{id}/tailor` | 20/hour | User ID |
| `POST /api/jobs/search` | 30/hour | User ID |
| `POST /api/email/draft` | 20/hour | User ID |

### Prompt injection guard

User-supplied text (CV content, job descriptions) is:
1. **Sanitised**: known injection patterns stripped (role overrides, instruction bypasses)
2. **Wrapped**: enclosed in XML tags (`<candidate_cv>...</candidate_cv>`) so Claude treats it as data
3. **Truncated**: capped at 15,000 chars to prevent token-stuffing

### CORS

Locked to `CORS_ORIGINS` env var. Default: `http://localhost:5173` (Vite dev server).
In production, set to your actual frontend domain only.

### Secrets in production

| Environment | Approach |
|---|---|
| Local dev | `.env` file (gitignored) |
| Staging/Prod | Platform env vars (Render, Fly.io) or secrets manager (AWS SM, Vault, Doppler) |

**Never** commit `.env` files. The `.env.example` template contains no real values.

---

## 11. Testing Guide

### Running tests

```bash
# Full suite
pytest tests/ -v

# Single file
pytest tests/test_auth.py -v

# Single test
pytest tests/test_auth.py::test_register_success -v

# With coverage
pytest tests/ --cov=app --cov-report=term-missing
```

### How fixtures work

- **`db_session`**: Creates an in-memory SQLite database, builds all tables, yields a session, then drops everything. Tests are fully isolated.
- **`client`**: Async `httpx.AsyncClient` using `ASGITransport` — no real HTTP server needed.
- **`test_user`**: Pre-created user with known credentials.
- **`auth_headers`**: Valid `Authorization: Bearer <token>` headers for `test_user`.

### Writing a new integration test

```python
@pytest.mark.asyncio
async def test_my_endpoint(client, auth_headers, db_session):
    # Setup: create necessary DB records
    ...

    # Act
    resp = await client.post("/api/my/endpoint",
        json={"key": "value"},
        headers=auth_headers,
    )

    # Assert
    assert resp.status_code == 200
    assert resp.json()["expected_key"] == "expected_value"
```

### Mocking external services

Claude and Adzuna calls are mocked in tests to avoid real API calls:

```python
from unittest.mock import AsyncMock, patch

@patch("app.services.claude_client.ask_for_json", new_callable=AsyncMock, return_value={...})
async def test_with_mocked_claude(mock_claude, client, auth_headers):
    ...
```

---

## 12. Deployment Guide & Runbook

### Local dev

```bash
uvicorn app.main:app --port 4000 --reload
# Logs appear in structured JSON in the terminal
```

### Docker (prod-like local)

```bash
docker compose up --build
# app:4000, postgres:5432, redis:6379
# Run migrations:
docker compose exec app alembic upgrade head
```

### Production deploy (Render / Fly.io / Railway)

1. **Create the service** pointing to `backend-python/`
2. **Build command**: `pip install -r requirements.txt`
3. **Start command**: `uvicorn app.main:app --host 0.0.0.0 --port $PORT --workers 4`
4. **Environment variables**: Set all required vars from the table in §6
5. **Database**: Provision a managed Postgres instance, set `DATABASE_URL=postgresql+asyncpg://...`
6. **Redis**: Provision Redis, set `REDIS_URL=redis://...`
7. **Migrations on deploy**: Add to deploy hook: `alembic upgrade head`

### On-call runbook

#### Claude API is down
- **Detection**: Health check shows `anthropic.circuit_state: "open"`. Swagger at `/api/health`.
- **Impact**: CV extraction, job matching, and email drafting fail with `503 ANTHROPIC_UNAVAILABLE`.
- **Action**: Circuit breaker auto-recovers after 60s. If prolonged, check https://status.anthropic.com.
- **Manual reset**: Restart the app (the circuit breaker state is in-memory).

#### Adzuna quota exhausted
- **Detection**: Adzuna returns 429; circuit breaker opens.
- **Impact**: Job search returns `503 ADZUNA_UNAVAILABLE`.
- **Action**: Check `/api/admin/metrics` for request counts. Upgrade to paid tier or enable Jooble fallback.

#### How to rotate API keys
1. Set the new key in your platform's env vars (Render dashboard, `fly secrets set`, etc.)
2. Restart/redeploy the service
3. The old key is immediately replaced — no code change needed

#### Investigating a user-reported error
1. Get the `request_id` from the error response shown to the user
2. Search structured logs: `grep "request_id" logs | grep "<the-id>"`
3. The log line contains method, path, status, duration, user_id, and the error details

#### GDPR data deletion
```bash
curl -X DELETE http://localhost:4000/api/auth/me \
  -H "Authorization: Bearer <user's_token>"
```
This cascades: deletes the user, all CVs, all searches, all generated files, all token usage records.

#### Database backup / restore

```bash
# Backup (Postgres)
pg_dump -U jobfinder jobfinder > backup_$(date +%Y%m%d).sql

# Restore
psql -U jobfinder jobfinder < backup_20260728.sql
```

---

## 13. How-To Guides

### How do I add a new API endpoint?

1. Create (or open) a router file in `app/routers/`
2. Add Pydantic schemas in `app/schemas/`
3. Write the route handler with appropriate dependencies:
   ```python
   @router.post("/my-route")
   async def my_handler(
       body: MySchema,
       user: User = Depends(get_current_user),
       db: AsyncSession = Depends(get_db),
   ):
       ...
   ```
4. If it's a new router file, register it in `app/main.py`:
   ```python
   app.include_router(my_router.router)
   ```
5. Add tests in `tests/test_my_feature.py`

### How do I add a new database table?

1. Create a model file in `app/models/my_model.py`
2. Import it in `app/models/__init__.py`
3. Run `alembic revision --autogenerate -m "add my_table"`
4. Review the generated migration, then: `alembic upgrade head`

### How do I add a new job search provider?

1. Open `app/services/job_search.py`
2. Write a `_search_<provider>()` function returning the same dict shape
3. Add retry + circuit breaker decorators
4. Call it from `search_jobs()` and merge results
5. Add the API key to `config.py` and `.env.example`

### How do I change the rate limit on an endpoint?

Edit `app/middleware/rate_limiter.py` — change the limit constant:
```python
UPLOAD_LIMIT = "20/hour"  # was 10/hour
```

### How do I add a new field to the CV schema?

1. Add the field to `CvData` in `app/schemas/cv.py`
2. Update the Claude extraction prompt in `app/services/cv_extractor.py`
3. If persisted, add a column to the `CV` model and create a migration

### How do I update the Claude prompt?

Each service has a `SYSTEM_PROMPT` constant at the top of the file:
- **Extraction**: `app/services/cv_extractor.py`
- **Matching**: `app/services/matcher.py`
- **Email drafting**: `app/services/email_drafter.py`

Edit the prompt string. No other code changes needed — the prompt is passed directly to `ask_for_json()`.

---

*Last updated: 2026-07-28. Generated alongside the codebase — keep in sync as you make changes.*
