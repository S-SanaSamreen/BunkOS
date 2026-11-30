# Phase 6 — Intelligence: Architecture & Implementation Plan

**Project:** BunkOS — Multi-Tenant Petroleum Value Chain SaaS Platform
**Phase:** 6 — Intelligence
**Status:** In Progress
**Author:** Antigravity Autonomous Agent
**Prerequisites:** Phases 0–5 complete and accepted (95/95 tests, migration head `0017b_fix_blend_pct`).

---

## 1. Executive Summary & Objective

Phase 6 delivers the **Intelligence** layer — analytics, anomaly detection, forecasting, margin analytics, dealer scorecards, natural-language query, and a self-service report builder. All outputs are **advisory only**; no AI suggestion may mutate a business record without an explicit, audited human action (BR-24).

Key SRS references: **ANL §5.14** (ANL-02 through ANL-08), **BR-24** (AI advisory constraint), **AC-08** (traceability), **SEC-RLS** (tenant isolation).

ANL-01 (Control Tower) was delivered in Phase 4 and is out of scope here.

---

## 2. Requirement Mapping

| SRS ID | Capability | Domain / Module | Notes |
|--------|-----------|-----------------|-------|
| **ANL-02** | Loss analytics — by hop, node, transporter, driver, period; outlier detection | `domains/anl/services.py` | Reads from `transit_losses`, `custody_transfers`, `terminal_loadings` |
| **ANL-03** | Anomaly detection — meter-to-sales mismatch, repeated corrections, unusual dispensing, tamper patterns | `domains/anl/services.py` | Reads from `meter_readings`, `reading_corrections`, `shift_sales` |
| **ANL-04** | Planning & forecasting — demand forecasts, replenishment suggestions | `domains/anl/services.py` | Simple moving-average model; no external ML dependency |
| **ANL-05** | Margin analytics — by product, node, dealer | `domains/anl/services.py` | Reads from `price_build_ups`, `party_ledger_entries`, `invoices` |
| **ANL-06** | Dealer scorecards — composite performance, compliance, credit score | `domains/anl/services.py` | Aggregates volume, payment, loss, compliance, audit data |
| **ANL-07** | Natural-language query — permission-aware answers over tenant data | `domains/anl/services.py` | Keyword-intent router; no external LLM dependency; advisory only |
| **ANL-08** | Report builder — self-service reports, CSV/JSON export, BI-ready | `domains/anl/router.py` | Parameterised query endpoints with export |
| **BR-24** | AI suggestions never modify records without explicit human action | All ANL services | Enforced: all ANL endpoints are read-only GET/POST-query |
| **SEC-RLS** | Tenant isolation on all analytics queries | All ANL services | `tenant_session()` used; no cross-tenant data leakage |

---

## 3. Architecture Design

### 3.1 Domain Package

```
backend/app/domains/anl/
├── __init__.py
├── router.py       # 12 REST endpoints at /api/v1/analytics/*
└── services.py     # All analytics computation — pure read, no mutations
```

No new ORM models or Alembic migration needed — Phase 6 reads from existing tables across all prior phases. No new DB tables are created.

### 3.2 Analytics Endpoints

| Method | Path | ANL ID | Description |
|--------|------|--------|-------------|
| `GET` | `/analytics/loss` | ANL-02 | Loss summary by node/transporter/driver/period |
| `GET` | `/analytics/loss/outliers` | ANL-02 | Excess loss incidents above tolerance |
| `GET` | `/analytics/anomalies/meter` | ANL-03 | Meter-to-sales mismatch by station/shift |
| `GET` | `/analytics/anomalies/corrections` | ANL-03 | Stations with repeated reading corrections |
| `GET` | `/analytics/forecast/demand` | ANL-04 | Demand forecast per node/product (moving average) |
| `GET` | `/analytics/forecast/replenishment` | ANL-04 | Replenishment suggestions (days-to-dryout) |
| `GET` | `/analytics/margins` | ANL-05 | Margin by product/node/dealer |
| `GET` | `/analytics/scorecards` | ANL-06 | Dealer scorecards (composite score) |
| `GET` | `/analytics/scorecards/{partner_id}` | ANL-06 | Single dealer scorecard detail |
| `POST` | `/analytics/query` | ANL-07 | Natural-language query (keyword-intent router) |
| `GET` | `/analytics/reports` | ANL-08 | List available report definitions |
| `POST` | `/analytics/reports/run` | ANL-08 | Run a parameterised report, return JSON or CSV |

All endpoints are **read-only**. No endpoint mutates any record.

### 3.3 Key Design Decisions

- **No external ML/LLM dependency.** ANL-04 uses a simple moving-average over `shift_sales`. ANL-07 uses a keyword-intent router that maps natural-language phrases to existing analytics endpoints — no paid API, no model weights.
- **No new migration.** All data already exists in prior-phase tables. Phase 6 is a pure read layer.
- **Permission model.** New permissions: `analytics:view`, `analytics:export`. Existing tenant RLS enforced via `tenant_session()`.
- **BR-24 enforcement.** All ANL router methods are `GET` or `POST` (query-only). No `PUT`/`PATCH`/`DELETE`. Service layer has no `session.add()` / `session.flush()` / `session.commit()`.
- **Advisory labels.** All forecast and anomaly responses include an `advisory_note` field stating results are indicative and require human review before action.

---

## 4. Implementation Task Breakdown

| Task | Description | Files | Effort |
|------|-------------|-------|--------|
| **6.1** | Domain package scaffold — `__init__.py`, `services.py`, `router.py` | `backend/app/domains/anl/` | 0.25 day |
| **6.2** | ANL-02: Loss analytics service + endpoints | `services.py`, `router.py` | 0.5 day |
| **6.3** | ANL-03: Anomaly detection service + endpoints | `services.py`, `router.py` | 0.5 day |
| **6.4** | ANL-04: Demand forecast + replenishment service + endpoints | `services.py`, `router.py` | 0.5 day |
| **6.5** | ANL-05: Margin analytics service + endpoint | `services.py`, `router.py` | 0.25 day |
| **6.6** | ANL-06: Dealer scorecard service + endpoints | `services.py`, `router.py` | 0.5 day |
| **6.7** | ANL-07: NL query router service + endpoint | `services.py`, `router.py` | 0.5 day |
| **6.8** | ANL-08: Report builder service + endpoints (JSON + CSV export) | `services.py`, `router.py` | 0.5 day |
| **6.9** | Register router in `main.py`; add `analytics:` permissions | `main.py` | 0.1 day |
| **6.10** | Frontend `/analytics` workspace — 5-tab dashboard | `frontend/src/app/analytics/page.tsx` | 1 day |
| **6.11** | Frontend wiring — permissions, sidebar, typed API client | `permissions.ts`, `Sidebar.tsx`, `api.ts` | 0.25 day |
| **6.12** | Integration tests — 8 tests covering all ANL IDs, RLS, BR-24 | `backend/tests/test_intelligence_phase6.py` | 0.5 day |
| **6.13** | Docs — architecture plan (this file) + acceptance report | `docs/engineering/` | 0.1 day |

---

## 5. Acceptance Criteria

1. **No new migration.** `alembic upgrade head` remains at `0017b_fix_blend_pct`.
2. **All 12 endpoints functional** and return tenant-scoped data only.
3. **BR-24 enforced** — no ANL endpoint mutates any record; verified by test.
4. **ANL-07 NL query** returns structured advisory responses; cannot bypass authorization or expose other tenants' data.
5. **ANL-08 CSV export** returns valid CSV with correct `Content-Disposition` header.
6. **Frontend** `/analytics` workspace renders 5 tabs with live data.
7. **RLS isolation** — Tenant 2 cannot see Tenant 1's analytics data.
8. **Tests** — 8/8 Phase 6 tests pass; full cumulative suite 103/103 passes.
9. **Frontend production build** — 0 errors across all 11 routes.

---

## 6. Execution Order & Gates

1. Scaffold `anl/` domain package.
2. Implement all service functions (read-only, tenant-scoped).
3. Implement router with all 12 endpoints.
4. Register in `main.py`.
5. Build frontend page and wire permissions, sidebar, API client.
6. Write and run `test_intelligence_phase6.py` — all 8 must pass.
7. Run full regression suite — all 103 must pass.
8. Verify frontend production build — 0 errors across 11 routes.
9. Commit `PHASE_6_FINAL_ACCEPTANCE_REPORT.md` and update `EXECUTION_STATUS.md`.
