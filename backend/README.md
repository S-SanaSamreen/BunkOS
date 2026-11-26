# BunkOS Backend

FastAPI modular monolith backend service for the BunkOS Petroleum Value Chain Platform.

## Setup Instructions

### 1. Prerequisites
- Python 3.11+ (verified on Python 3.13.14)
- Docker & Docker Compose (for PostgreSQL 16)

### 2. Environment Setup
```powershell
# From repository root
cd backend

# Create virtual environment (optional if using system python)
python -m venv .venv
.\.venv\Scripts\Activate.ps1

# Install dependencies
pip install -e ".[dev]"
```

### 3. Database Migrations
Migrations run as `bunkos_migrator` (schema owner):
```powershell
# Run pending migrations
python -m alembic upgrade head

# Rollback last migration
python -m alembic downgrade -1
```

### 4. Running Backend Tests
```powershell
# Run all tests (API, DB roles, and RLS isolation suite)
python -m pytest

# Run tests with verbose output
python -m pytest -v
```

### 5. Running the Development Server
```powershell
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```
- Health endpoint: `http://localhost:8000/api/v1/health`
- API documentation: `http://localhost:8000/docs`
