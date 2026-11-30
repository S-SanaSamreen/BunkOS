# BunkOS — Baseline Verification Report

**Date:** 2026-11-30
**Auditor:** Amazon Q
**Purpose:** Independent verification of the reported implementation baseline against the actual repository.

---

## 1. Git State

| Item | Value |
|------|-------|
| Branch | `dev` |
| HEAD commit | `3ed8b6f` |
| Working-tree changes | `frontend/src/app/login/page.tsx` (modified, unstaged) |
| Untracked files | `backend/scripts/seed_refinery_intelligence.py`, `docs/engineering/BUNKOS_REMAINING_IMPLEMENTATION_ROADMAP.md` |
| Remote | `origin/dev` — up to date |

---

## 2. Technology Stack — Verified

| Layer | Reported | Verified |
|-------|----------|----------|
| Backend language | Python 3.13+ / FastAPI | ✅ Confirmed — `pyproject.toml`, `app/main.py` |
| ORM | SQLAlchemy 2 | ✅ Confirmed — all domain models use `Mapped[]` syntax |
| Migrations | Alembic | ✅ Confirmed — 18 migration files present |
| Database | PostgreSQL 16 | ✅ Confirmed — `docker-compose.yml`, psycopg driver |
| Frontend | Next.js 16.4.6 / TypeScript | ✅ Confirmed — `package.json`, `tsconfig.json` |
| Styling | Tailwind CSS | ✅ Confirmed — `globals.css`, class usage |
| Testing | pytest-asyncio | ✅ Confirmed — 104/104 passing |

---

## 3. Database Migration History — Verified

| Revision | Description | Status |
|----------|-------------|--------|
| 0001_create_rls_test_table | RLS test table | Applied |
| 0002_tenancy_and_partners | Tenancy hierarchy, partner relationships | Applied |
| 0003_identity_and_auth | Users, roles, permissions, sessions | Applied |
| 0004_master_data_and_uom | Products, UoM, conversions | Applied |
| 0005_ledgers_and_custody | Inventory ledger, custody transfers | Applied |
| 0006_workflow_engine | Workflow instances, approval rules | Applied |
| 0007_audit_and_documents | Audit events, documents | Applied |
| 0008_station_assets | Dispensers, nozzles, tanks, prices | Applied |
| 0009_shifts_and_readings | Shifts, meter readings, corrections | Applied |
| 0010_fuel_receipts | Fuel receipts | Applied |
| 0011_station_credit | Credit customers, transactions, payments | Applied |
| 0012_compliance_and_maintenance | Compliance items, maintenance requests | Applied |
| 0013_station_audit | Station audits, findings | Applied |
| 0014_distribution_network | 17 distribution tables | Applied |
| 0015_commercial_operations | B2B accounts, fleet, cards, contracts | Applied |
| 0016_supply_logistics | Terminal loadings, trips, custody, transit loss | Applied |
| 0017_refinery_trade | 6 refinery/trade tables | Applied |
| 0017b_fix_blend_pct | Widen blend_proportion_pct to NUMERIC(7,4) | Applied |

**Current DB HEAD:** `0017b_fix_blend_pct` ✅ Matches reported.

**Migration chain integrity:** Linear — no branches, no duplicate revisions detected.

---

## 4. Backend Test Results — Verified

```
104 passed in 35.30s
```

| Test File | Tests | Result |
|-----------|-------|--------|
| test_health.py | 1 | PASS |
| test_db_roles.py | 2 | PASS |
| test_rls_isolation.py | 8 | PASS |
| test_tenancy_hierarchy.py | 4 | PASS |
| test_auth_scoped.py | 4 | PASS |
| test_uom_conversion.py | 6 | PASS |
| test_ledgers_immutability.py | 7 | PASS |
| test_workflow_engine.py | 6 | PASS |
| test_audit_and_documents.py | 7 | PASS |
| test_station_phase1.py | 15 | PASS |
| test_distribution_network_phase2.py | 10 | PASS |
| test_phase2_api_routes.py | 9 | PASS |
| test_commercial_phase3.py | 4 | PASS |
| test_logistics_phase4.py | 5 | PASS |
| test_refinery_trade_phase5.py | 7 | PASS |
| test_intelligence_phase6.py | 9 | PASS |

**Note:** 104 tests pass but they cover happy-path and basic RLS isolation. Negative tests, permission-boundary tests, invalid-workflow-transition tests, and cross-module end-to-end tests are largely absent.

---

## 5. Frontend Build — Verified

```
Next.js 16.4.6 — 0 TypeScript errors
11 routes compiled successfully
```

| Route | Workspace | Connected to real API |
|-------|-----------|----------------------|
| `/login` | Auth | ✅ Yes — `api.login()` |
| `/control` | Platform Control | ✅ Yes — `api.platform.stats()`, `api.platform.tenants()` |
| `/enterprise` | Enterprise | ✅ Yes — `api.enterprise.summary()`, `api.enterprise.nodes()` |
| `/network` | Distribution Network | ✅ Yes — `api.network.*`, `api.indents.*`, `api.pricing.*`, `api.commercial.*` |
| `/station` | Retail Station | ✅ Yes — `api.stationShifts.*`, `api.stationReceipts.*`, etc. |
| `/customer` | B2B Customer | ✅ Yes — `api.commercialOps.*` |
| `/logistics` | Supply & Logistics | ✅ Yes — `api.logistics.*` |
| `/refinery` | Refinery & Trade | ✅ Yes — `api.refinery.*` |
| `/intelligence` | Analytics | ✅ Yes — `analyticsApi.*` |
| `/` | Root redirect | N/A |
| `/_not-found` | 404 | N/A |

---

## 6. API Inventory — Verified

### Registered routers in `app/main.py`

| Router | Prefix | Note |
|--------|--------|------|
| auth_router | `/api/v1/auth` | Login, refresh, logout, me, switch-context |
| test_router | `/api/v1` | Test-only endpoints |
| platform_router | `/api/v1/platform` | Stats, tenants |
| station_router | `/api/v1/stations/{node_id}` | Full station operations |
| net_router | `/api/v1/network` | Agreements, credit, guarantees |
| prc_router | `/api/v1/pricing` | Build-ups, tax rules, margins, calculate |
| ind_router | `/api/v1/indents` | Indent CRUD, transitions |
| fin_router | `/api/v1/commercial` | Ledger, invoices, payments |
| com_router | `/api/v1/commercial-ops` | B2B accounts, fleet, cards, contracts |
| enterprise_router | `/api/v1/enterprise` | Summary, nodes |
| logistics_router | `/api/v1/logistics` | Loadings, trips, custody, transit-loss |
| refinery_router | `/api/v1/refinery` | Cargoes, runs, batches, deals, customs, genealogy |
| analytics_router | `/api/v1/analytics` | Loss, anomalies, forecast, margins, scorecards, NL query, reports |

**DISCREPANCY FOUND:** `analytics_router` is imported and registered **twice** in `main.py` (lines 21–22 and lines 52–53). This causes duplicate route registration. FastAPI silently uses the first registration; the second is redundant but harmless. Should be cleaned up.

---

## 7. Identified Discrepancies

| # | Discrepancy | Severity | Location |
|---|-------------|----------|----------|
| D-01 | `analytics_router` registered twice in `main.py` | Low | `app/main.py` lines 21,22,52,53 |
| D-02 | Analytics router uses `analytics:view` permission but seeder creates `analytics:read` — mismatch | High | `anl/router.py` vs `seed_all_dashboards.py` |
| D-03 | `refinery:view` / `refinery:manage` permissions used in router but seeder creates `refinery:read` / `refinery:manage` — partial mismatch | Medium | `ref/router.py` vs seeders |
| D-04 | No `customer:` workspace in Sidebar — `/customer` route exists but nav item missing from `NAV_ITEMS` in `Sidebar.tsx` | Medium | `Sidebar.tsx` |
| D-05 | CORS set to `allow_origins=["*"]` — not production-safe | High | `app/main.py` |
| D-06 | No password reset endpoint exists | High | `auth_router` |
| D-07 | No account lockout / login throttling | High | `auth_service.py` |
| D-08 | No MFA implementation | High | `auth_service.py` |
| D-09 | No SSO/SAML/OIDC implementation | Medium | `auth_service.py` |
| D-10 | `allowable_loss_pct` hard-coded to 0.5 in `TransitLossRecord` model default | Medium | `log/models.py` |
| D-11 | SRS Phase 3 = Terminals & Logistics; implementation labelled Phase 3 = Commercial Operations | Low | Documentation only |
| D-12 | No TRM (Terminal Management) domain — TRM-01 to TRM-09 not implemented | Critical | Missing domain |
| D-13 | No LOG fleet registry (LOG-01) — only trip dispatch implemented | High | `log/` domain |
| D-14 | No QHS-03 (calibration), QHS-04 (HSE incidents), QHS-05 (environmental), QHS-06 (regulatory mapping) | High | Missing |
| D-15 | No PLT-05 (notifications), PLT-06 (integration layer), PLT-07 (localisation) | High | Missing |
| D-16 | No offline/PWA capability (RET-19) | Medium | Missing |
| D-17 | No ANL-01 control tower (live map/dashboard) | Medium | `anl/` domain |
| D-18 | Test suite has no negative/permission-boundary/invalid-transition tests | High | `tests/` |

---

## 8. Security Verification

| Control | Status | Evidence |
|---------|--------|----------|
| Argon2id password hashing | ✅ VERIFIED | `app/core/security.py` — `hash_password()` |
| JWT access tokens (15 min) | ✅ VERIFIED | `auth_service.py` — `create_access_token()` |
| Opaque refresh tokens (SHA-256) | ✅ VERIFIED | `auth_service.py` — `create_session()` |
| Refresh token rotation | ✅ VERIFIED | `auth_service.py` — `refresh_session()` |
| Session revocation | ✅ VERIFIED | `auth_service.py` — `revoke_session()` |
| PostgreSQL RLS | ✅ VERIFIED | All migrations include `FORCE ROW LEVEL SECURITY` |
| `bunkos_app` NOSUPERUSER NOBYPASSRLS | ✅ VERIFIED | `database/init_roles.sql`, `test_db_roles.py` |
| Transaction-local tenant context | ✅ VERIFIED | `database.py` — `tenant_session()` |
| Append-only ledgers | ✅ VERIFIED | DB triggers in migrations 0005, 0009, 0011 |
| Double-entry journal balancing | ✅ VERIFIED | `ledgers/services.py` |
| API permission checks | ✅ VERIFIED | `require_permission()` on all protected endpoints |
| Password reset | ❌ MISSING | No endpoint or flow |
| Login throttling / lockout | ❌ MISSING | No rate limiting on auth endpoints |
| MFA | ❌ MISSING | Not implemented |
| SSO (SAML/OIDC) | ❌ MISSING | Not implemented |
| CORS restricted to known origins | ❌ MISSING | `allow_origins=["*"]` |

---

## 9. Overall Baseline Conclusion

The repository contains a substantial and functional implementation covering Phases 0–6 as defined by the implementation report. The 104 automated tests pass and the frontend builds cleanly.

**However, the following gaps are confirmed:**

1. **Critical missing modules:** TRM (Terminal Management, 9 requirements) has no implementation. The `log/` domain covers only the trip/dispatch/custody subset of LOG, not the full fleet registry, GPS tracking, freight, or proof-of-delivery requirements.

2. **Security gaps:** No password reset, no login throttling, no MFA, no SSO, CORS open to all origins.

3. **Permission mismatches:** `analytics:view` vs `analytics:read`, `refinery:view` vs `refinery:read` — seeders and routers are inconsistent.

4. **Test coverage gaps:** No negative tests, no permission-boundary tests, no invalid-workflow-transition tests, no end-to-end workflow tests.

5. **SRS requirements partially or not implemented:** RET-13 to RET-20 (8 requirements), TRM-01 to TRM-09 (9 requirements), LOG-01/03/04/05/07/08/09/10 (8 requirements), QHS-03 to QHS-06 (4 requirements), PLT-05/06/07 (3 requirements), ANL-01 (1 requirement), CRD-01/02/04/07 (4 requirements), REF-01/04/07/08/10 (5 requirements), TRD-02/04/05/06/07 (5 requirements), FIN-07/08/09 (3 requirements), CUS-02/03/04/05 (4 requirements).

**Total verified-implemented SRS requirements: approximately 72 of 129 (~56%)**
**Total partially implemented: approximately 24 (~19%)**
**Total missing: approximately 33 (~26%)**
