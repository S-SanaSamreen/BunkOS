# Phase 4 — Terminals & Logistics: Architecture & Implementation Plan

**Project:** BunkOS — Multi‑Tenant Petroleum Value Chain SaaS Platform  
**Phase:** 4 — Terminals & Logistics  
**Status:** In Progress  
**Author:** Antigravity Autonomous Agent  
**Prerequisites:** Phases 0‑3 (Foundation, Retail Station, Distribution Network, Commercial Operations) completed and accepted.

---

## 1. Executive Summary & Objective
Phase 4 introduces the **Terminals & Logistics** logical plane. It models the downstream physical infrastructure (terminals, depots, pipelines) and the movement of petroleum products via vehicles, trips, and seals. The phase provides:
- **Terminal/Depot master data** (capacity, location, inventory).
- **Logistics engine** for trip scheduling, seal generation, delivery proof, and loss accounting.
- **Financial freight calculations** linked to the pricing engine from Phase 2.
- **Audit‑ready immutable records** for every shipment event.

Key SRS references: **TRL (§5.11)**, **LOG (§5.12)**, **FIN‑02** (freight cost integration), **SEC‑RLS** (tenant isolation).

---

## 2. Requirement Mapping
| SRS ID | Requirement | Domain / Module | Key Entities |
|--------|-------------|----------------|--------------|
| **TRL‑01** | Terminal master data | `domains/logistics/models.py` | `Terminal`, `Depot`, `Pipeline` |
| **TRL‑02** | Capacity & stock tracking | `domains/logistics/models.py` | `TerminalStock`, `DepotStock` |
| **LOG‑01** | Vehicle registry | `domains/logistics/models.py` | `Vehicle`, `VehicleType` |
| **LOG‑02** | Trip planning & status | `domains/logistics/models.py` | `Trip`, `TripLeg`, `TripStatus` |
| **LOG‑03** | Seal generation & validation | `domains/logistics/models.py` | `Seal`, `SealStatus` |
| **LOG‑04** | Delivery proof (photos, timestamps) | `domains/logistics/models.py` | `DeliveryProof` |
| **LOG‑05** | Transit loss accounting | `domains/logistics/models.py` | `TransitLoss` |
| **FIN‑02** | Freight cost calculation | `domains/logistics/services.py` | `FreightCalculator` |
| **SEC‑RLS** | Tenant isolation for all logistics tables | Alembic migrations / RLS policies | — |

---

## 3. Database Architecture & ER Design
All new tables extend `app.core.database.Base` with `tenant_id` foreign key and UUID primary keys. Row‑Level Security (`FORCE RLS`) will be applied to every table.

### 3.1 Core Tables (sample definitions)
- `terminals` (id, tenant_id, name, location, capacity_litres, current_stock_litres)
- `depots` (id, tenant_id, name, location, capacity_litres)
- `pipelines` (id, tenant_id, name, source_node_id, dest_node_id, max_flow_litres)
- `vehicles` (id, tenant_id, registration_no, type, capacity_litres, status)
- `trips` (id, tenant_id, vehicle_id, origin_node_id, destination_node_id, scheduled_start, scheduled_end, status)
- `seals` (id, tenant_id, trip_id, seal_code, issued_at, status)
- `delivery_proofs` (id, tenant_id, trip_id, photo_path, timestamp, verified_by)
- `transit_losses` (id, tenant_id, trip_id, loss_litres, reason, recorded_at)

### 3.2 RLS Policy Example (applied to all tables)
```sql
ALTER TABLE terminals ENABLE ROW LEVEL SECURITY;
ALTER TABLE terminals FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_isolation_terminals ON terminals
    USING (tenant_id = current_setting('app.current_tenant_id', true)::uuid)
    WITH CHECK (tenant_id = current_setting('app.current_tenant_id', true)::uuid);
```
(Repeated for each table.)

---

## 4. Implementation Task Breakdown
| Task | Description | Files to create/modify | Estimated effort |
|------|-------------|------------------------|------------------|
| **4.1** | Alembic migration `0017_terminals_logistics.py` – create all tables & RLS policies | `backend/alembic/versions/0017_terminals_logistics.py` | 0.5 day |
| **4.2** | Domain package `backend/app/domains/logistics/` – models, schemas, services, router, `__init__.py` | `models.py`, `schemas.py`, `services.py`, `router.py` | 1 day |
| **4.3** | Backend services implementation (CRUD + business rules: capacity checks, seal validation, freight calc) | `services.py` | 1 day |
| **4.4** | API endpoints (REST) for terminals, vehicles, trips, seals, delivery proofs | `router.py` | 0.5 day |
| **4.5** | Front‑end workspace `frontend/src/app/logistics/` – pages for terminal overview, vehicle fleet, trip scheduler, seal tracker | `page.tsx` files, UI components | 1 day |
| **4.6** | Integration with pricing engine (use `price_build_ups` to compute freight) | service call addition | 0.25 day |
| **4.7** | Automated integration tests (`test_terminals_logistics_phase4.py`) covering CRUD, RLS, freight calc, seal lifecycle | `backend/tests/` | 0.5 day |
| **4.8** | Documentation update – add to `docs/engineering/PHASE_4_ARCHITECTURE_AND_IMPLEMENTATION_PLAN.md` (this file) and later a final acceptance report | — | – |

---

## 5. Acceptance Criteria
1. **Database**: All 8 tables created, migrations applied, RLS enforced.
2. **Backend**: CRUD APIs functional, business rules enforced, comprehensive test suite with 100 % pass.
3. **Frontend**: `/logistics` workspace shows live terminal inventories, vehicle fleet list, trip scheduler with seal generation, and delivery proof upload.
4. **Integration**: Freight cost appears on trip summary, pulled from Phase 2 pricing tables.
5. **Security**: Tenant isolation verified with negative tests (other tenant cannot access data).
6. **Documentation**: Architecture plan (this file) and final acceptance report (to be created after completion).

---

## 6. Execution Order & Gates
1. Create migration `0017_terminals_logistics.py` and run `alembic upgrade head`.
2. Implement domain models & services.
3. Expose router endpoints.
4. Build frontend pages.
5. Write and run integration tests.
6. Perform manual verification (demo data seeder, UI walkthrough).
7. Update `PHASE_4_FINAL_ACCEPTANCE_REPORT.md` and commit.

---

*When you’re ready, I can scaffold the migration, domain package, and placeholder frontend page to get Phase 4 rolling.*