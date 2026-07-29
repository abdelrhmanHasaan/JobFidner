# Production Deployment Guide

This guide will walk you through deploying JobFinder to a production environment. 

Since JobFinder uses **FastAPI**, **React**, **Redis**, and **Celery**, the easiest and most modern way to deploy this stack is using a Platform-as-a-Service (PaaS) like **Render**, **Railway**, or a unified **Docker VPS** (like DigitalOcean or AWS EC2).

---

## 1. Preparing the Environment Variables (`.env`)

In production, you cannot use `.env.example` defaults. You must inject these directly into your hosting platform's environment variable manager.

### Required Variables for Production:
```env
# ── Server & Security ──
# Change this to something randomly generated and secret!
# (You can generate one by running `openssl rand -hex 32` in your terminal)
JWT_SECRET=your_super_secret_production_key_do_not_share

# Your production frontend domain (e.g., https://jobfinder.com)
CORS_ORIGINS=https://your-frontend-domain.com

# ── AI Integration ──
# The LLM model to use (e.g., gemini/gemini-1.5-pro, openai/gpt-4o, nvidia/meta/llama3-70b-instruct)
LLM_MODEL=gemini/gemini-1.5-flash
GEMINI_API_KEY=your_real_api_key

# ── Job APIs ──
ADZUNA_APP_ID=your_real_app_id
ADZUNA_APP_KEY=your_real_app_key

# ── Database & Redis ──
# In production, swap SQLite for PostgreSQL
DATABASE_URL=postgresql+asyncpg://user:pass@host:port/dbname
REDIS_URL=redis://user:pass@host:port
```

---

## 2. Dockerizing the Application

We already have a `docker-compose.yml` and `Dockerfile` in the `backend-python` folder. This setup creates three containers:
1. **API**: The FastAPI web server.
2. **Worker**: The Celery background task processor.
3. **Redis**: The message broker.

### Testing Docker Locally Before Shipping
To ensure everything works together:
```bash
cd backend-python
docker-compose up --build -d
```
This builds your images and runs them in the background. If it succeeds, your backend is production-ready.

---

## 3. Deployment Options

### Option A: Railway (Easiest, Recommended for Full Stack)
Railway is perfect because it handles databases, Redis, and code in one place.

1. **Create an account** at [Railway.app](https://railway.app/).
2. **Provision Databases**:
   - Create a **PostgreSQL** database.
   - Create a **Redis** instance.
3. **Deploy Backend**:
   - Connect your GitHub repo.
   - Select the `backend-python` folder.
   - Add the Environment Variables (copy the `DATABASE_URL` and `REDIS_URL` that Railway just generated for you).
   - *Note: You will need to deploy this folder twice. Once with the start command `uvicorn app.main:app --host 0.0.0.0 --port 4000` (for the API) and once with `celery -A app.core.celery_app worker` (for the Worker).*
4. **Deploy Frontend**:
   - Create a new service from the same GitHub repo, select the `frontend` folder.
   - Railway will automatically detect it is a Vite React app and build it.
   - Set an environment variable: `VITE_API_URL=https://your-railway-backend-url.up.railway.app` (you will need to update `api.ts` to use this env var instead of hardcoding `/api`).

### Option B: VPS (DigitalOcean / AWS EC2 / Hetzner)
If you want absolute control and cheaper scaling.

1. Provision a Linux server (Ubuntu 22.04).
2. Install Docker and Git.
3. Clone your repository.
4. Set your `.env` file securely on the server.
5. Run `docker-compose up -d --build` in the `backend-python` directory.
6. **Frontend Serving**:
   - Run `npm run build` in the `frontend` directory.
   - Use **Nginx** to serve the `dist/` folder and reverse-proxy `/api` requests to your running Docker container on port `4000`.

---

## 4. Frontend Production Tweaks

Before building the frontend for production, ensure your `src/lib/api.ts` points to the correct backend.

Currently, it looks like this:
```typescript
export const api = axios.create({
  baseURL: '/api',
  // ...
})
```
If you are deploying the frontend on Vercel/Netlify and the backend on Railway, change it to:
```typescript
export const api = axios.create({
  baseURL: import.meta.env.VITE_API_URL || '/api',
  withCredentials: true,
  // ...
})
```
Then, add `.env.production` in the `frontend` folder:
```env
VITE_API_URL=https://api.yourdomain.com/api
```

---

## 5. Pre-Flight Checklist
- [ ] Have you changed `JWT_SECRET`?
- [ ] Have you set `CORS_ORIGINS` to only allow your frontend domain?
- [ ] Have you run Alembic migrations against your production database? (`alembic upgrade head`)
- [ ] Are your API keys restricted/scoped in your provider's dashboard? (e.g. Gemini key restricted to your server IP/domain).
- [ ] Is your frontend using HTTPS? (`HttpOnly` cookies with `Secure=True` will **silently fail** on non-HTTPS connections in production).
