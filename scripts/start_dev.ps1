<# 
  JobFinder — One-Click Dev Startup Script
  Launches: Database migrations + FastAPI server + Celery worker + Frontend dev server
  No Redis required! Uses filesystem broker for Celery automatically.
#>

Write-Host ""
Write-Host "============================================" -ForegroundColor Cyan
Write-Host "   JobFinder — Starting All Services...     " -ForegroundColor Cyan
Write-Host "============================================" -ForegroundColor Cyan
Write-Host ""

$rootDir = Split-Path -Parent $PSScriptRoot
if (-not $rootDir) { $rootDir = Split-Path -Parent (Get-Location) }
$backendDir = Join-Path $rootDir "backend-python"
$frontendDir = Join-Path $rootDir "frontend"

# ── Step 1: Backend Setup ──────────────────────────────────────────────
Write-Host "[1/5] Activating Python virtual environment..." -ForegroundColor Yellow
$venvActivate = Join-Path $backendDir "venv\Scripts\Activate.ps1"
if (-not (Test-Path $venvActivate)) {
    Write-Host "  ERROR: Virtual environment not found at $backendDir\venv" -ForegroundColor Red
    Write-Host "  Run: cd backend-python && python -m venv venv && .\venv\Scripts\activate && pip install -r requirements.txt" -ForegroundColor Red
    exit 1
}

# ── Step 2: Run Migrations ─────────────────────────────────────────────
Write-Host "[2/5] Running database migrations..." -ForegroundColor Yellow
$env:PYTHONPATH = $backendDir
Push-Location $backendDir
& $venvActivate
alembic upgrade head
if ($LASTEXITCODE -ne 0) {
    Write-Host "  WARNING: Migration had issues (may already be up to date)." -ForegroundColor DarkYellow
}
Pop-Location

# ── Step 3: Start FastAPI ──────────────────────────────────────────────
Write-Host "[3/5] Starting FastAPI backend on port 4000..." -ForegroundColor Yellow
$backendJob = Start-Process powershell -ArgumentList @(
    "-NoExit", "-Command",
    "Set-Location '$backendDir'; & '$venvActivate'; `$env:PYTHONPATH='.'; uvicorn app.main:app --reload --port 4000"
) -PassThru

Start-Sleep -Seconds 2

# ── Step 4: Start Celery Worker ────────────────────────────────────────
Write-Host "[4/5] Starting Celery worker (filesystem broker)..." -ForegroundColor Yellow
$celeryJob = Start-Process powershell -ArgumentList @(
    "-NoExit", "-Command",
    "Set-Location '$backendDir'; & '$venvActivate'; `$env:PYTHONPATH='.'; celery -A app.tasks.celery_app worker --loglevel=info -P solo"
) -PassThru

Start-Sleep -Seconds 2

# ── Step 5: Start Frontend ─────────────────────────────────────────────
Write-Host "[5/5] Starting React frontend on port 5173..." -ForegroundColor Yellow
if (-not (Test-Path (Join-Path $frontendDir "node_modules"))) {
    Write-Host "  Installing frontend dependencies first..." -ForegroundColor DarkYellow
    Push-Location $frontendDir
    npm install
    Pop-Location
}
$frontendJob = Start-Process powershell -ArgumentList @(
    "-NoExit", "-Command",
    "Set-Location '$frontendDir'; npm run dev"
) -PassThru

# ── Done ───────────────────────────────────────────────────────────────
Write-Host ""
Write-Host "============================================" -ForegroundColor Green
Write-Host "   All services started successfully!       " -ForegroundColor Green
Write-Host "============================================" -ForegroundColor Green
Write-Host ""
Write-Host "  Frontend:  http://localhost:5173" -ForegroundColor Cyan
Write-Host "  Backend:   http://localhost:4000" -ForegroundColor Cyan
Write-Host "  API Docs:  http://localhost:4000/docs" -ForegroundColor Cyan
Write-Host ""
Write-Host "  Press Ctrl+C in each terminal window to stop." -ForegroundColor DarkGray
Write-Host ""
