# JobFinder — AI Career Assistant

> **Your personal AI-powered career coach** — upload your CV, get matched to real jobs, tailor your resume in one click, draft cold emails, and even build a CV from scratch through a chat interview. All local, all free.

---

## 🎯 What Can JobFinder Do?

### 1. 📄 AI CV Parser & Extractor
Upload your existing CV (PDF or DOCX) and the AI automatically extracts **structured data** from it:
- Full name, contact info, location
- Professional headline and summary
- Work experience (role, company, duration, bullets)
- Education history (degree, institution, year)
- Skills, certifications, and languages

The AI then asks you **smart clarifying questions** to fill in any gaps (e.g., job type preference, salary expectations, desired location).

### 2. 🔍 Intelligent Job Search & AI Scoring
Search for real jobs from **Adzuna** (a global job board with millions of listings) and the AI automatically:
- Extracts the best keywords from your CV if you don't specify any
- Searches across any location with optional remote-only filter
- **Scores every job 0–100** against your CV with an explanation of the match
- Highlights missing keywords you'd need to improve your score
- Results are **cached for 15 minutes** — no redundant API calls

### 3. 🎨 One-Click Tailored CV Generator
Pick any job from your search results, click **"AI Tailor"**, and get a **professionally formatted `.docx` CV** that is:
- Rewritten to highlight skills relevant to that specific job
- Formatted to match the structure of your uploaded CV (or a clean default)
- Ready to download instantly
- Idempotent — the same job+CV combo always returns the same cached file

### 4. ✉️ AI Email Drafter
For any job in your search results, get a **personalised cold-outreach email** drafted:
- Subject line, full email body, and a recipient hint
- Tailored to the specific job title, company, and your CV background
- Copy-paste or open with mailto — **the app never sends email on your behalf**
- Results are cached per job+CV combo (idempotent)

### 5. 💬 AI Chat CV Creator (Build from Scratch)
Don't have a CV? Start a **conversational AI interview** with the Career Counselor agent:
- The AI asks one question at a time — job target, experience, education, skills
- Saves structured CV data in the background using **tool calling** (invisible to you)
- You can stop at any time and the partially-built CV is saved
- Once done, use all the other features (job search, tailor, email) on your AI-built CV

### 6. 🔐 Secure JWT Authentication
- Register / login with email + password
- Tokens stored as **HttpOnly cookies** (not in localStorage — XSS-safe)
- Automatic token refresh via refresh token cookie
- JWT expiry: access tokens (24h), refresh tokens (30 days)
- **RBAC** — admin role for the metrics dashboard

### 7. 📊 Admin Metrics Dashboard
Admin users can access `/admin` to see:
- Total users, CVs, and job searches in the system
- Today's LLM token usage (input / output / total)
- Real-time circuit breaker status (LLM provider, Adzuna API)

### 8. 🛡️ GDPR Compliance
- **Data export** — download all your data (CVs, searches, generated files) as JSON
- **Account deletion** — permanently wipe your account and all associated data in one click

---

## 🖥️ Frontend Pages

| Route | Page | Description |
|-------|------|-------------|
| `/login` | Login | Email/password login form |
| `/register` | Register | Account creation with consent checkbox |
| `/dashboard` | Dashboard | Overview of your CVs and recent job searches |
| `/cv/upload` | Upload CV | Drag-and-drop PDF/DOCX upload with extraction preview |
| `/cv/:id/clarify` | Clarify CV | Answer AI follow-up questions to refine your CV |
| `/cv/create` | Chat Creator | Conversational AI interview to build CV from scratch |
| `/cv/:id/search` | Job Search | Search and score jobs against a specific CV |
| `/jobs/search` | Job Search | Search across all your CVs |
| `/admin` | Admin | Token usage metrics, circuit breaker status |

---


- **Frontend:** React (Vite), TypeScript, Tailwind CSS v3, shadcn/ui, TanStack Query
- **Backend:** Python (FastAPI), SQLAlchemy (Async), SQLite (auto-created), Celery
- **AI Router:** LiteLLM — supports NVIDIA, Gemini, OpenAI, Anthropic (swap with one `.env` change)
- **Authentication:** JWT with `HttpOnly` secure cookies & RBAC
- **Background Tasks:** Celery with filesystem broker (no Redis required for local dev)

---

## 🛠️ Prerequisites

1. **Node.js** (v18+) — [Download](https://nodejs.org/)
2. **Python** (3.10+) — [Download](https://www.python.org/downloads/)

That's it. No Redis, no PostgreSQL, no Docker needed for local development.

---

## ⚡ Quick Start (One Command)

After completing the **First-Time Setup** below, you can start the entire app with a single command:

```powershell
.\scripts\start_dev.ps1
```

This opens **3 terminal windows** automatically:
| Window | Service | URL |
|--------|---------|-----|
| Terminal 1 | FastAPI Backend | http://localhost:4000 |
| Terminal 2 | Celery Worker | (background task processor) |
| Terminal 3 | React Frontend | http://localhost:5173 |

---

## 🔧 First-Time Setup

You only need to do this **once** when you first clone the project.

### 1. Backend

```bash
cd backend-python
```

**Create and activate a virtual environment:**
```bash
# Windows
python -m venv venv
.\venv\Scripts\activate

# macOS/Linux
python -m venv venv
source venv/bin/activate
```

**Install Python dependencies:**
```bash
pip install -r requirements.txt
```

**Configure environment variables:**
```bash
cp .env.example .env
```

Open `.env` and configure your AI provider. You only need **one** API key — whichever provider you want to use:

```env
# Pick your AI model (examples):
LLM_MODEL=gemini/gemini-1.5-flash          # Google Gemini
# LLM_MODEL=nvidia/meta/llama3-70b-instruct  # NVIDIA
# LLM_MODEL=gpt-4o                           # OpenAI
# LLM_MODEL=claude-sonnet-4-20250514               # Anthropic

# Then fill in the matching API key:
GEMINI_API_KEY=your_key_here
```

**Run database migrations** (creates `jobfinder.db` automatically):
```bash
# Windows PowerShell
$env:PYTHONPATH="."
alembic upgrade head

# macOS/Linux
PYTHONPATH=. alembic upgrade head
```

### 2. Frontend

```bash
cd frontend
npm install
```

---

## 🚀 Running the App (Manual Method)

If you prefer to start services manually instead of using the startup script, open **3 separate terminals**:

**Terminal 1 — Backend API:**
```bash
cd backend-python
.\venv\Scripts\activate
$env:PYTHONPATH="."
uvicorn app.main:app --reload --port 4000
```

**Terminal 2 — Celery Worker:**
```bash
cd backend-python
.\venv\Scripts\activate
$env:PYTHONPATH="."
celery -A app.tasks.celery_app worker --loglevel=info -P solo
```

**Terminal 3 — Frontend:**
```bash
cd frontend
npm run dev
```

Open your browser at **http://localhost:5173** and you're ready to go!

---

## 🔐 Authentication & First Login

1. Navigate to **http://localhost:5173**.
2. Click **Create a new account** and register with any email/password.
3. Log in to access the dashboard.

### (Optional) Grant Admin Access
To access the `/admin` metrics dashboard, promote a user manually:
```bash
# Open SQLite (or any DB viewer)
sqlite3 backend-python/jobfinder.db
```
```sql
UPDATE users SET role = 'admin' WHERE email = 'your@email.com';
```

---

## 🤖 Switching AI Providers

Change the model in your `.env` file — no code changes needed:

| Provider | `LLM_MODEL` value | API Key Variable |
|----------|-------------------|------------------|
| Google Gemini | `gemini/gemini-1.5-flash` | `GEMINI_API_KEY` |
| NVIDIA NIM | `nvidia/meta/llama3-70b-instruct` | `NVIDIA_API_KEY` |
| OpenAI | `gpt-4o` | `OPENAI_API_KEY` |
| Anthropic | `claude-sonnet-4-20250514` | `ANTHROPIC_API_KEY` |

After saving `.env`, restart the backend server.

---

## 📁 Project Structure

```
JobFinder/
├── scripts/
│   └── start_dev.ps1        # One-click startup script
│
├── backend-python/
│   ├── alembic/              # Database migrations
│   ├── app/
│   │   ├── auth/             # Security, JWT, RBAC
│   │   ├── middleware/       # Rate limiters, error handlers
│   │   ├── models/           # SQLAlchemy DB models
│   │   ├── routers/          # API endpoints (auth, cv, jobs, email, admin)
│   │   ├── schemas/          # Pydantic validation schemas
│   │   ├── services/         # Universal LLM Router & AI logic
│   │   ├── tasks/            # Celery background tasks
│   │   └── utils/            # Resilience, caching, prompt guards
│   ├── docker/               # Dockerfile & docker-compose (for production)
│   ├── tests/                # Pytest test suite
│   └── requirements.txt
│
├── frontend/
│   ├── src/
│   │   ├── components/       # UI components (shadcn) & Layouts
│   │   ├── features/         # Domain components (auth, cv, jobs)
│   │   ├── lib/              # Axios instance, query client
│   │   ├── router/           # React Router setup
│   │   └── types/            # TypeScript definitions
│   ├── tailwind.config.js
│   └── package.json
│
├── .gitignore
└── README.md                 # ← You are here
```

---

## 🐳 Production Deployment (Docker)

For production, use the Docker setup which includes PostgreSQL and Redis:

```bash
cd backend-python/docker
docker-compose up --build -d
```

This spins up 4 containers: API, Celery Worker, PostgreSQL, and Redis.

See `PRODUCTION_DEPLOYMENT.md` for the full deployment guide.
