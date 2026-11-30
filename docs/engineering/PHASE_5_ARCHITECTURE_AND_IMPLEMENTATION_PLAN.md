# Phase 5 — Refinery & Trade: Architecture & Implementation Plan

**Project:** BunkOS — Multi-Tenant Petroleum Value Chain SaaS Platform
**Phase:** 5 — Refinery & Trade
**Status:** Completed
**Author:** Antigravity Autonomous Agent
**Prerequisites:** Phases 0–4 (Foundation, Retail Station, Distribution Network, Commercial Operations, Terminals & Logistics) completed and accepted.

---

## 1. Executive Summary & Objective

Phase 5 introduces the **Refinery & Trade (CRD / REF / TRD / TRC)** upstream plane. It models the commercial and accounting view of the crude-to-product pipeline — from crude cargo nomination and shore receipt, through refinery processing runs and product yield, to trade deal management, customs documentation, and end-to-end batch genealogy traceability.

BunkOS records the **commercial and accounting view only**; it does not control process units, DCS/SCADA systems, or physical refinery equipment.

Key SRS references: **CRD §5.2** (Crude Sourcing), **REF §5.3** (Refinery Operations), **TRD §5.4** (Trade & Customs), **TRC §5.13** (Batch Traceability), **BR-13** (quality gate), **BR-21** (customs document gate), **SEC-RLS** (tenant isolation).

---

## 2. Requirement Mapping

| SRS ID | Requirement | Domain / Module | Key Entities |
|--------|-------------|-----------------|--------------|
| **CRD-01 – CRD-07** | Crude cargo nomination, tracking, shore receipt, outturn loss | `domains/ref/models.py` | `CrudeCargo` |
| **REF-02 – REF-06, REF-09** | Refinery runs, product yield, mass balance, lab quality gate | `domains/ref/models.py` | `RefineryRun`, `ProductBatch` |
| **TRD-01, TRD-03, TRD-06, TRD-08** | Trade deals, customs entries, clearance milestones | `domains/ref/models.py` | `TradeDeal`, `CustomsEntry` |
| **TRC-01 – TRC-04** | Batch genealogy, forward/backward trace, hold/recall, blend confidence | `domains/ref/models.py` | `BatchGenealogyLink` |
| **BR-13** | Quality-blocked batches cannot be released without lab approval | `domains/ref/services.py` | `ProductBatch.quality_status` |
| **BR-21** | Customs document gate — clearance required before trade deal confirmation | `domains/ref/services.py` | `CustomsEntry.status` |
| **AC-08, AC-10, AC-11** | Traceability, import cargo outturn, mass balance | `domains/ref/services.py` | All entities |
| **SEC-RLS** | Tenant isolation for all Phase 5 tables | Alembic migrations / RLS policies | — |

---

## 3. Database Architecture & ER Design

All new tables extend `app.core.database.Base` with `tenant_id` foreign key and UUID primary keys. `FORCE ROW LEVEL SECURITY` is applied to every table; `bunkos_app` is granted `SELECT, INSERT, UPDATE, DELETE`.

### 3.1 Core Tables

| Table | Key Columns | Notes |
|-------|-------------|-------|
| `crude_cargoes` | `id`, `tenant_id`, `cargo_number`, `vessel_name`, `origin_country`, `nominated_qty_mt`, `discharged_qty_mt`, `outturn_loss_mt`, `status` | Status enum: `NOMINATED → LOADING → IN_TRANSIT → DISCHARGING → DISCHARGED` |
| `refinery_runs` | `id`, `tenant_id`, `run_number`, `cargo_id`, `crude_input_mt`, `total_yield_mt`, `mass_balance_variance_pct`, `status`, `completed_at` | Status enum: `PLANNED → IN_PROGRESS → COMPLETED → ABORTED` |
| `product_batches` | `id`, `tenant_id`, `batch_number`, `run_id`, `product_id`, `yield_qty_mt`, `blend_proportion_pct`, `quality_status`, `hold_reason`, `released_at` | Quality enum: `PENDING → APPROVED / ON_HOLD / REJECTED` (BR-13) |
| `trade_deals` | `id`, `tenant_id`, `deal_number`, `deal_type`, `counterparty_name`, `product_id`, `quantity_mt`, `price_per_mt`, `incoterms`, `status`, `confirmed_at` | Type enum: `PURCHASE / SALE`; Status: `OPEN → CONFIRMED → SETTLED / CANCELLED` |
| `customs_entries` | `id`, `tenant_id`, `entry_number`, `deal_id`, `entry_type`, `declared_qty_mt`, `duty_amount`, `currency`, `status`, `cleared_at` | Type enum: `IMPORT / EXPORT`; Status: `DRAFT → FILED → UNDER_REVIEW → CLEARED / REJECTED` (BR-21) |
| `batch_genealogy_links` | `id`, `tenant_id`, `batch_id`, `source_cargo_id`, `blend_proportion_pct`, `is_held`, `hold_reason` | TRC forward/backward trace; hold/recall propagation |

### 3.2 RLS Policy Pattern (applied to all 6 tables)

```sql
ALTER TABLE crude_cargoes ENABLE ROW LEVEL SECURITY;
ALTER TABLE crude_cargoes FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_isolation ON crude_cargoes
    USING (tenant_id = current_setting('app.tenant_id', TRUE)::uuid)
    WITH CHECK (tenant_id = current_setting('app.tenant_id', TRUE)::uuid);
GRANT SELECT, INSERT, UPDATE, DELETE ON crude_cargoes TO bunkos_app;
```

*(Repeated for each table.)*

### 3.3 Notable Constraints

- `blend_proportion_pct` typed as `NUMERIC(7,4)` to accommodate 100.0000 (pure single-origin batch).
- `batch_genealogy_links` cross-domain FKs (`loading_id`, `trip_id`, `custody_id`) stored as plain UUIDs — referential integrity enforced at service layer to avoid cross-domain DB coupling.

---

## 4. Implementation Task Breakdown

| Task | Description | Files | Effort |
|------|-------------|-------|--------|
| **5.1** | Alembic migration `0017_refinery_trade.py` — create 6 tables with FORCE RLS + grants | `backend/alembic/versions/0017_refinery_trade.py` | 0.5 day |
| **5.2** | Fixup migration `0017b_fix_blend_pct.py` — widen `blend_proportion_pct` to `NUMERIC(7,4)` | `backend/alembic/versions/0017b_fix_blend_pct.py` | 0.1 day |
| **5.3** | Domain models — SQLAlchemy ORM for all 6 entities with enums and relationships | `backend/app/domains/ref/models.py` | 0.5 day |
| **5.4** | Pydantic V2 schemas with `ConfigDict(from_attributes=True)` | `backend/app/domains/ref/schemas.py` | 0.25 day |
| **5.5** | Async service layer — cargo status + outturn loss, run completion + mass balance, quality decisions with `session.refresh()`, deal confirmation, customs status, genealogy CRUD, hold/recall propagation | `backend/app/domains/ref/services.py` | 1 day |
| **5.6** | 14 REST endpoints at `/api/v1/refinery/*` — cargoes, runs, batches, deals, customs, genealogy forward/backward trace | `backend/app/domains/ref/router.py` | 0.5 day |
| **5.7** | Register router in FastAPI app factory; add model imports to `__init__.py` | `backend/app/main.py`, `backend/app/models/__init__.py` | 0.1 day |
| **5.8** | Frontend dashboard `/refinery` — 4-tab page (Crude Cargoes, Refinery Runs, Product Batches, Trade Deals) | `frontend/src/app/refinery/page.tsx` | 1 day |
| **5.9** | Frontend wiring — permissions, sidebar nav, typed API client + 6 response interfaces | `permissions.ts`, `Sidebar.tsx`, `api.ts` | 0.25 day |
| **5.10** | Integration tests — 7 tests covering full lifecycle, RLS isolation, hold/recall, genealogy trace | `backend/tests/test_refinery_trade_phase5.py` | 0.5 day |
| **5.11** | Documentation — this architecture plan + `PHASE_5_FINAL_ACCEPTANCE_REPORT.md` | `docs/engineering/` | 0.1 day |

---

## 5. API Endpoint Design

| Method | Path | Description |
|--------|------|-------------|
| `GET` | `/api/v1/refinery/cargoes` | List crude cargoes |
| `POST` | `/api/v1/refinery/cargoes` | Register new cargo |
| `PATCH` | `/api/v1/refinery/cargoes/{id}/status` | Advance cargo status + compute outturn loss |
| `GET` | `/api/v1/refinery/runs` | List refinery runs |
| `POST` | `/api/v1/refinery/runs` | Schedule new run |
| `POST` | `/api/v1/refinery/runs/{id}/complete` | Complete run + compute mass balance variance |
| `GET` | `/api/v1/refinery/batches` | List product batches |
| `POST` | `/api/v1/refinery/batches` | Create product batch |
| `PATCH` | `/api/v1/refinery/batches/{id}/quality` | Quality decision (APPROVED / ON_HOLD / REJECTED) |
| `POST` | `/api/v1/refinery/batches/{id}/hold` | Place batch on hold (BR-13) |
| `GET` | `/api/v1/refinery/deals` | List trade deals |
| `POST` | `/api/v1/refinery/deals` | Create trade deal |
| `POST` | `/api/v1/refinery/deals/{id}/confirm` | Confirm deal |
| `GET` | `/api/v1/refinery/customs` | List customs entries |
| `POST` | `/api/v1/refinery/customs` | Create customs entry |
| `PATCH` | `/api/v1/refinery/customs/{id}/status` | Advance customs status (BR-21 gate) |
| `POST` | `/api/v1/refinery/genealogy` | Create genealogy link |
| `GET` | `/api/v1/refinery/genealogy/backward/{batch_id}` | Backward trace: batch → source cargoes |
| `GET` | `/api/v1/refinery/genealogy/forward/{cargo_id}` | Forward trace: cargo → derived batches |

---

## 6. Acceptance Criteria

1. **Database**: All 6 tables created, migrations applied clean, FORCE RLS enforced, `bunkos_app` grants in place.
2. **Backend**: All 19 endpoints functional; BR-13 and BR-21 business rules enforced; `session.refresh()` used after all flush operations to prevent `DetachedInstanceError`.
3. **Services**: Outturn loss auto-computed on cargo DISCHARGED; mass balance variance auto-computed on run COMPLETE; hold/recall propagates to all genealogy links.
4. **Frontend**: `/refinery` workspace renders 4 tabs with live data, quality status highlighting, and hold/rejected row styling.
5. **Security**: Tenant isolation verified — Tenant 2 cannot read Tenant 1's cargoes, runs, batches, deals, customs, or genealogy links.
6. **Tests**: 7/7 Phase 5 tests pass; full cumulative suite 95/95 passes.
7. **Documentation**: This architecture plan and `PHASE_5_FINAL_ACCEPTANCE_REPORT.md` committed to `docs/engineering/`.

---

## 7. Execution Order & Gates

1. Create and apply migration `0017_refinery_trade.py` → verify `alembic upgrade head`.
2. Apply fixup `0017b_fix_blend_pct.py` → verify `blend_proportion_pct` precision.
3. Implement `models.py` → `schemas.py` → `services.py` → `router.py`.
4. Register router in `main.py`; update `models/__init__.py`.
5. Build frontend page and wire permissions, sidebar, API client.
6. Write and run `test_refinery_trade_phase5.py` — all 7 must pass.
7. Run full regression suite — all 95 must pass.
8. Verify frontend production build — 0 errors across all 10 routes.
9. Commit `PHASE_5_FINAL_ACCEPTANCE_REPORT.md` and update `EXECUTION_STATUS.md`.
