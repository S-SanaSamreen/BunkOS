# BunkOS Database Configuration

## Database Roles & Privilege Model

In compliance with **SRS §3.2, §10, §11** and `database/AGENTS.md`, BunkOS strictly enforces database role separation:

1. **`bunkos_migrator`** (DDL Schema Owner)
   - Owns the `bunkos_db` database and schema.
   - Executes Alembic migrations.
   - Defines tables, indexes, constraints, and Row-Level Security (RLS) policies.

2. **`bunkos_app`** (DML Runtime Application User)
   - Used by the FastAPI backend runtime.
   - Granted `CONNECT` on `bunkos_db`, and `SELECT, INSERT, UPDATE, DELETE` on application tables.
   - **Security Invariants**:
     - `NOSUPERUSER` (cannot bypass security checks)
     - `NOBYPASSRLS` (subject to all PostgreSQL Row-Level Security policies)
     - `NOCREATEDB`, `NOCREATEROLE` (cannot alter database structure or roles)

## Local Initialization

The database container automatically runs `init_roles.sql` upon initial startup via Docker Compose.
