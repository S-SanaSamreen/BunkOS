# BunkOS Database Architecture & Security Guide

## 1. Database Roles & Privilege Model

In compliance with **SRS §3.2, §10, §11** and `database/AGENTS.md`, BunkOS strictly enforces database role separation:

1. **`bunkos_migrator`** (DDL Schema Owner)
   - Owns the `bunkos_db` database and schema.
   - Executes Alembic migrations.
   - Defines tables, indexes, constraints, and Row-Level Security (RLS) policies.
   - Credentials configured separately (`MIGRATOR_USER`, `MIGRATOR_PASSWORD`).

2. **`bunkos_app`** (DML Runtime Application User)
   - Used by the FastAPI backend runtime.
   - Granted `CONNECT` on `bunkos_db`, and `SELECT, INSERT, UPDATE, DELETE` on application tables.
   - **Security Invariants**:
     - `NOSUPERUSER` (cannot bypass security checks)
     - `NOBYPASSRLS` (subject to all PostgreSQL Row-Level Security policies)
     - `NOCREATEDB`, `NOCREATEROLE` (cannot alter database structure or roles)

---

## 2. Row-Level Security (RLS) Policy Behaviour

All tenant-owned tables enforce the following standard RLS architecture:
- `ALTER TABLE <table_name> ENABLE ROW LEVEL SECURITY;`
- `ALTER TABLE <table_name> FORCE ROW LEVEL SECURITY;` (ensures table owner and all users are subject to RLS).
- **Tenant Isolation Policy for `bunkos_app`**:
  ```sql
  CREATE POLICY <table_name>_tenant_isolation ON <table_name>
      FOR ALL
      TO bunkos_app
      USING (tenant_id = nullif(current_setting('app.current_tenant_id', true), '')::uuid)
      WITH CHECK (tenant_id = nullif(current_setting('app.current_tenant_id', true), '')::uuid);
  ```
  - `USING` controls read, update, and delete access.
  - `WITH CHECK` controls insert and update mutation access.
  - `nullif(..., '')` safely returns `NULL` when the tenant setting is missing or empty, denying all operations.

---

## 3. Database Connection & Transaction Lifecycle

```text
[FastAPI Request]
      │
      ▼
1. Acquire Connection from SQLAlchemy Pool
      │
      ▼
2. Begin Transaction (`session.begin()`)
      │
      ▼
3. Set Transaction-Local Tenant Context:
   SELECT set_config('app.current_tenant_id', :tenant_id, true);
      │  (The 3rd argument `true` scopes the variable strictly to this transaction)
      ▼
4. Execute Tenant Queries (RLS filters rows transparently)
      │
      ▼
5. Commit or Rollback Transaction
      │  (PostgreSQL automatically resets `app.current_tenant_id` to empty/null)
      ▼
6. Return Connection to Pool (`pool_reset_on_return='rollback'`)
```

### Why Session-Level Settings & DISCARD ALL Are Prohibited
- `set_config(..., false)` (session-level) would pollute pooled connections.
- `DISCARD ALL` cannot be run inside an active transaction in PostgreSQL (raises error).
- Therefore, **transaction-local `set_config(..., true)` is the authoritative isolation mechanism**.

---

## 4. Alembic Migration Commands

Migrations run using the schema owner role (`bunkos_migrator`):

```powershell
cd backend

# View current revision
python -m alembic current

# Run pending migrations to head
python -m alembic upgrade head

# Rollback one migration
python -m alembic downgrade -1

# Create a new migration revision
python -m alembic revision -m "description_of_change"
```

---

## 5. Local Test Commands

Execute automated tests against local PostgreSQL 16:

```powershell
cd backend

# Run all tests
python -m pytest

# Run RLS isolation tests with verbose output
python -m pytest tests/test_rls_isolation.py -v
```

---

## 6. Known Limitations & Task Boundaries

- **Task 0.2 Scope**: This task establishes the RLS foundation and verifies it against the `rls_test_entity` table.
- **Future Hierarchy**: Tenant hierarchy models (`enterprises`, `business_units`, `nodes`) and partner data-sharing policies will be introduced in Task 0.3.
- **Ledger Immutability**: Dedicated append-only physical and financial ledger rules (revoking UPDATE/DELETE for `bunkos_app`) will be implemented in Task 0.6.
