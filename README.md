# JobFinder — AI Career Assistant

JobFinder is an intelligent career acceleration platform that helps users analyze their CVs against job descriptions, tailor applications, and streamline the job application process using AI.

## 🚀 Tech Stack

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
