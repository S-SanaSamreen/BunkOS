# BunkOS — Petroleum Value Chain Platform

BunkOS is a multi-tenant SaaS platform that digitizes and reconciles the petroleum value chain from crude sourcing and refining, through terminals, distributors, and sub-dealers, down to retail pump stations and end customers.

## Technology Stack

- **Backend**: Python 3.13+, FastAPI, SQLAlchemy 2, Alembic, Pydantic v2
- **Database**: PostgreSQL 16 with Row-Level Security (RLS) and strict role separation
- **Frontend**: React / Next.js, TypeScript, Tailwind CSS
- **Local Infrastructure**: Docker Compose

---

## Local Development Setup

### 1. Prerequisites
- Docker Desktop with Compose v2
- Python 3.11+ (verified on Python 3.13.14)
- Git

### 2. Start PostgreSQL Container
```powershell
# Start PostgreSQL 16 with health check enabled
docker compose up -d

# Check health status
docker inspect --format='{{json .State.Health.Status}}' bunkos-postgres
```

To stop the database:
```powershell
docker compose down
```

### 3. Database Roles & Security
Database initialization creates two distinct roles (see `database/init_roles.sql`):
- `bunkos_migrator`: DDL schema owner (runs migrations)
- `bunkos_app`: DML runtime application role (`NOSUPERUSER`, `NOBYPASSRLS`)

### 4. Backend Setup & Test Execution
```powershell
cd backend

# Create and activate virtual environment (optional)
python -m venv .venv
.\.venv\Scripts\Activate.ps1

# Install backend dependencies
pip install -e ".[dev]"

# Run test suite
python -m pytest

# Start FastAPI development server
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```
- Health Check: `http://localhost:8000/api/v1/health`
- Swagger OpenAPI Docs: `http://localhost:8000/api/v1/docs`

---

## Repository Structure

```text
BunkOS/
├── .gitignore
├── README.md
├── docker-compose.yml              # PostgreSQL 16 container definition
├── database/
│   ├── init_roles.sql              # Database roles & privilege separation
│   └── README.md
├── backend/
│   ├── pyproject.toml              # Backend dependencies & pytest configuration
│   ├── README.md
│   ├── app/
│   │   ├── main.py                 # FastAPI application factory & health route
│   │   └── core/
│   │       └── config.py           # Application settings
│   └── tests/
│       ├── conftest.py             # Pytest async fixtures
│       ├── test_health.py          # API health check test
│       └── test_db_roles.py        # Database role privilege & health tests
├── frontend/
│   └── README.md                   # Frontend placeholder (Task 0.9)
├── infrastructure/
│   └── README.md                   # Infrastructure documentation
└── BunkOS_Antigravity_Instructions/ # Reference instructions & authoritative SRS (untouched)
```
