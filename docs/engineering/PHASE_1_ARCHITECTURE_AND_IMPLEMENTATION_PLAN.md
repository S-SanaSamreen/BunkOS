# Phase 1 Architecture and Implementation Plan
# BunkOS — Retail Station Operations

**Date:** 2026-11-26
**Status:** Draft — awaiting owner review before implementation begins
**SRS baseline:** BunkOS SRS v2.1
**Phase 0 commit:** b3ddfaf (docs), ae55a81 (Task 0.9), 97df88a (Task 0.8)

---

## 1. Phase 0 Dependency Audit

### 1.1 What Phase 0 delivered (verified against actual code)

| Component | Location | Reusable in Phase 1 |
|-----------|----------|---------------------|
| `Base` declarative base, async engine, `tenant_session`, `set_tenant_context` | `app/core/database.py` | Yes — all domain models inherit `Base`; all services use `tenant_session` |
| `Settings`, `database_url`, `migrator_database_url` | `app/core/config.py` | Yes — extend with Phase 1 config keys |
| Argon2id hashing, JWT access/refresh tokens | `app/core/security.py` | Yes — unchanged |
| `get_authenticated_session`, `require_permission` FastAPI deps | `app/core/dependencies.py` | Yes — every Phase 1 endpoint uses these |
| `Tenant`, `Enterprise`, `BusinessUnit`, `LegalEntity`, `Region`, `Node` | `app/domains/platform/models.py` | Yes — `Node` is the station anchor; `Tenant` scopes all rows |
| `PartnerRelationship`, `DataSharingPolicy` | `app/domains/platform/models.py` | Yes — credit customer partner links in Phase 2; foundation ready |
| `User`, `Role`, `Permission`, `RoleAssignment`, `SessionRecord` | `app/domains/platform/models.py` | Yes — attendant/manager role assignments drive shift access |
| `AuthService`, `TenancyService`, `PartnerService` | `app/domains/platform/` | Yes — login, session, permission resolution unchanged |
| `UnitOfMeasure`, `Product`, `ProductGrade` | `app/domains/master_data/models.py` | Yes — nozzle fuel type references `Product`; receipts use `UoMConversionEngine` |
| `UoMConversionEngine` | `app/domains/master_data/uom_service.py` | Yes — receipt quantity standardization, BR-12 |
| `InventoryLedger`, `CustodyTransfer`, `FinancialJournal`, `FinancialJournalLine` | `app/domains/ledgers/models.py` | Yes — fuel receipts post to `InventoryLedger`; credit transactions post to `FinancialJournal` |
| `InventoryLedgerService`, `FinancialLedgerService` | `app/domains/ledgers/services.py` | Yes — receipt finalization, inventory adjustments, credit journal posting |
| `WorkflowDefinition`, `WorkflowInstance`, `WorkflowHistory` | `app/domains/workflow/models.py` | Yes — shift lifecycle already modelled as `SHIFT_LIFECYCLE`; maintenance uses workflow |
| `WorkflowEngineService` | `app/domains/workflow/services.py` | Yes — `setup_standard_shift_workflow` already defines the 8-state shift machine |
| `AuditEvent`, `AuditService` | `app/domains/audit/models.py` | Yes — every high-impact Phase 1 action records an audit event |
| `Document`, `DocumentService` | `app/domains/audit/models.py` | Yes — compliance documents, receipt attachments, maintenance attachments |
| RLS policies on all tables | migrations 0001–0007 | Yes — Phase 1 tables follow the same pattern |
| `prevent_ledger_tampering()` trigger function | migration 0005 | Yes — reused for meter readings immutability |
| Frontend `AuthContext`, `ProtectedRoute`, `WorkspaceShell`, `Sidebar` | `frontend/src/` | Yes — Station workspace shell already exists; add Station module pages |
| UI primitives: `StatCard`, `Card`, `EmptyState`, `ErrorState`, `LoadingState` | `frontend/src/components/ui/` | Yes — all Phase 1 pages use these |

### 1.2 Migration chain state

```
0001_rls_test
0002_tenancy_and_partners
0003_identity_and_auth
0004_master_data_and_uom
0005_ledgers_and_custody        ← prevent_ledger_tampering() defined here
0006_workflow_engine            ← SHIFT_LIFECYCLE workflow defined in service
0007_audit_and_documents        ← HEAD
```

Phase 1 adds migrations 0008–0013 (one per task group).

### 1.3 Existing shift workflow states (already in `WorkflowEngineService`)

`DRAFT → OPEN → IN_PROGRESS → PENDING_VERIFICATION → VERIFIED → CLOSED`
Side branches: `IN_PROGRESS → EXCEPTION → IN_PROGRESS`, `DRAFT → CANCELLED`

These match SRS §4.2 exactly. Phase 1 instantiates this workflow per shift record.

### 1.4 What Phase 0 does NOT provide (Phase 1 must add)

- Station asset models: `Dispenser`, `Nozzle`, `StorageTank`
- Shift domain model (`Shift` entity linking to `WorkflowInstance`)
- Meter reading models (`MeterReading`, `ReadingCorrection`)
- Sales reconciliation models (`ShiftSalesRecord`, `PaymentBreakdown`)
- Fuel receipt models (`FuelReceipt`, `FuelReceiptLine`)
- Station credit models (`CreditCustomer`, `CreditTransaction`, `CreditPayment`)
- Compliance document lifecycle (extends Phase 0 `Document` with station-specific fields)
- Maintenance request models (`MaintenanceRequest`, `MaintenanceUpdate`)
- Station audit models (`StationAudit`, `AuditFinding`)
- Price record model (`StationPrice`) — effective-dated selling price per product per node
- API routers for all of the above
- Frontend Station workspace pages (shift list, reading entry, receipt form, etc.)

---

## 2. Phase 1 Scope

### 2.1 Requirements included in Phase 1 (SRS §5.1, §14)

| ID | Capability | Phase 1 status |
|----|-----------|----------------|
| RET-01 | Station configuration — dispensers, nozzles, tanks, fuel types, payment methods | **Required** |
| RET-02 | Shift lifecycle — states, assignment, conflict prevention, history | **Required** |
| RET-03 | Meter readings — nozzle-level opening and closing | **Required** |
| RET-04 | Reading validation — rollover rule, missing/duplicate/out-of-sequence | **Required** |
| RET-05 | Corrections and verification — controlled reversal, verifier record | **Required** |
| RET-06 | Sales reconciliation — expected sales, payment breakup, variance, exception | **Required** |
| RET-07 | Fuel inventory — opening + received − dispensed ± adjustments = closing | **Required** |
| RET-08 | Fuel receipts — supplier, tanker, ordered/delivered/received, tank, docs | **Required** |
| RET-09 | Station credit — customers, limits, utilisation, transactions, payments, aging | **Required** |
| RET-10 | Compliance documents — authority, issue/expiry, renewal history, alerts | **Required** |
| RET-11 | Maintenance — preventive and corrective, workflow, vendor, cost, attachments | **Required** |
| RET-12 | Station audit — system vs observed, variance, evidence, corrective action | **Required** |
| QHS-02 | Licences and permits — expiry alerts at configurable lead times | **Required** (station scope) |
| PLT-02 | Rules engine foundation — tolerance and threshold configuration | **Required** (variance thresholds) |
| PLT-03 | Units and conversion | **Already done in Phase 0** |
| PLT-08 | Master data — product, UoM | **Already done in Phase 0** |
| PLT-09 | Audit log | **Already done in Phase 0** |

### 2.2 Requirements deferred from Phase 1

| ID | Capability | Deferred to | Reason |
|----|-----------|-------------|--------|
| RET-13 | Linked receipts (indent/trip/seal linkage) | Phase 3 | Requires Phase 2 indent and Phase 3 trip/logistics |
| RET-14 | Wet-stock management (ATG dip reconciliation) | Phase 1 optional / Phase 3 | ATG integration is optional; manual dip can be Phase 1 extension |
| RET-15 | Device integration (dispenser totalizer, ATG) | Phase 3–4 | Hardware integration not approved yet |
| RET-16 | Price sync from enterprise price notices | Phase 2 | Requires Phase 2 pricing module; Phase 1 uses manually entered station prices |
| RET-17 | Non-fuel and new energy (CNG, EV, lubricants) | Phase 1 optional | Configurable product model supports it; UI deferred |
| RET-18 | Calibration certificates | Phase 1 (via RET-10/QHS-02) | Covered by compliance document model with calibration type |
| RET-19 | Offline mode | Phase 1 deferred | Requires PWA/service-worker design decision; manual fallback in Phase 1 |
| RET-20 | Station KPIs | Phase 1 basic / Phase 4 full | Basic shift summary in Phase 1; network ranking in Phase 4 |
| PRC-03 | Station selling price history | Phase 1 foundation | Simple effective-dated price record per node/product; full price build-up in Phase 2 |

### 2.3 Items requiring owner clarification before implementation

See Section 9 (Open Decisions).

---

## 3. Domain Architecture

### 3.1 Domain boundary

All Phase 1 entities live in `backend/app/domains/station/`. This domain:
- Owns its models, services, schemas, routers and tests
- References Phase 0 models by foreign key only (no direct imports of Phase 0 service internals)
- Posts to Phase 0 ledger services (`InventoryLedgerService`, `FinancialLedgerService`) through explicit service calls
- Fires `AuditService.record()` for every high-impact action
- Instantiates `WorkflowEngineService` for shift and maintenance lifecycles

### 3.2 Node as the station anchor

A `Node` with `node_type = STATION` is the station. Phase 1 adds assets that belong to a node:

```
Node (STATION)
├── Dispenser (1..N per node)
│   └── Nozzle (1..N per dispenser, dynamic count per RET-01)
└── StorageTank (1..N per node)
    └── linked to Product/Grade
```

### 3.3 Shift as the operational unit

```
Shift
├── node_id → Node
├── workflow_instance_id → WorkflowInstance (SHIFT_LIFECYCLE)
├── MeterReading (opening + closing per nozzle)
│   └── ReadingCorrection (append-only correction history)
├── ShiftSalesRecord (one per shift, computed on close)
│   └── PaymentBreakdown (one row per payment method)
└── posted to InventoryLedger on close (DISPENSE event)
```

### 3.4 Fuel receipt flow

```
FuelReceipt
├── node_id → Node (receiving station)
├── product_id → Product
├── receiving_tank_id → StorageTank
├── ordered_qty / delivered_qty / received_qty (BR-07)
├── status: DRAFT → VERIFIED → FINALIZED
└── on FINALIZED → InventoryLedgerService.record_movement(RECEIPT)
                 → AuditService.record(RECEIPT.FINALIZED)
```

### 3.5 Station credit

```
CreditCustomer
├── tenant_id, node_id
├── credit_limit (Numeric 18,4)
├── current_utilisation (derived, never stored as editable total)
└── CreditTransaction (append-only)
    └── CreditPayment (append-only)
```

Credit utilisation is always computed from the ledger, never from an editable field.

### 3.6 Compliance documents

Extends Phase 0 `Document` model. Phase 1 adds a `ComplianceItem` table that:
- References `Document` for the actual file metadata
- Adds `authority`, `issue_date`, `expiry_date`, `alert_days` (configurable: 90/60/30/7)
- Tracks renewal history via Document versioning (already in Phase 0)

### 3.7 Maintenance

```
MaintenanceRequest
├── node_id, asset_type, asset_id
├── workflow_instance_id → WorkflowInstance (MAINTENANCE_LIFECYCLE)
│   States: REPORTED → ASSIGNED → IN_PROGRESS → COMPLETED → VERIFIED → CLOSED
├── vendor, estimated_cost, actual_cost (Numeric 18,4)
└── attachments via Document references
```

### 3.8 Station audit

```
StationAudit
├── node_id, conducted_by (user_id), audit_date
├── status: DRAFT → IN_PROGRESS → PENDING_REVIEW → CLOSED
└── AuditFinding (1..N per audit)
    ├── category (FUEL | METER | SALES | PAYMENT | CREDIT | DOCUMENT | OPERATIONS)
    ├── system_value, observed_value, variance (Numeric 18,4)
    ├── evidence (text + Document references)
    └── corrective_action, closed_at
```

### 3.9 Effective-dated station price

```
StationPrice
├── node_id, product_id, grade_id (optional)
├── selling_price (Numeric 18,4), currency
├── effective_from (DateTime with timezone) — BR-16
├── effective_to (DateTime with timezone, nullable)
└── created_by, approved_by
```

Sales reconciliation always uses the price whose `effective_from <= shift.open_time` and `effective_to IS NULL OR effective_to > shift.open_time`.

---
