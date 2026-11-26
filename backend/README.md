# BunkOS Backend

FastAPI modular monolith backend service for the BunkOS Petroleum Value Chain Platform.

## Setup Instructions

### 1. Prerequisites
- Python 3.11+ (verified on Python 3.13.14)
- Docker & Docker Compose (for PostgreSQL 16)

### 2. Environment Setup
```bash
# From repository root
cd backend

# Create virtual environment (optional if using system python)
python -m venv .venv
# Windows PowerShell:
.\.venv\Scripts\Activate.ps1
# Linux/macOS:
source .venv/bin/activate

# Install dependencies
pip install -e ".[dev]"
```

### 3. Running Backend Tests
```bash
# Run pytest from backend directory
pytest
```

### 4. Running the Development Server
```bash
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```
Health endpoint: `http://localhost:8000/api/v1/health`
API documentation: `http://localhost:8000/docs`
