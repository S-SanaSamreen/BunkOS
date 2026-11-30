# BunkOS — Agent Execution Plan
**Date:** 2026-12-01 | **Based on:** Sprint 0 audit, Gap Register, SRS v2.1 §14 roadmap

---

## Execution Principles

- Never rebuild working modules. Extend existing architecture.
- Every task maps to at least one SRS requirement ID.
- No task is complete without passing tests and a frontend build.
- Do not modify applied Alembic migrations — create new ones.
- Do not bypass tenant isolation or permission checks.

---

## Sprint 1 — Security & Auth Hardening
**Exit condition:** All auth gaps closed; no P1 security gaps remain.

| Task | Gap | SRS | Files to change | Tests required |
|---|---|---|---|---|
| S1-T1 | Password reset flow | GAP-27 | platform/auth_router.py, auth_service.py, migration 0018_password_reset | test_auth_scoped.py: reset flow |
| S1-T2 | Login throttling + lockout | GAP-28 | auth_service.py, platform/models.py (failed_attempts) | test_auth_scoped.py: brute force |
| S1-T3 | TOTP MFA (privileged roles) | GAP-29 | platform/models.py (mfa_secret), auth_router.py | test_auth_scoped.py: MFA flow |
| S1-T4 | Negative + permission-boundary tests | GAP-32 | tests/test_permissions.py (new file) | 403 for wrong role/tenant on every domain |

---

## Sprint 2 — Terminal Management (TRM)
**Exit condition:** Full terminal stock ledger, gantry loading and quality-at-dispatch implemented.

| Task | Gap | SRS | Files to change | Tests required |
|---|---|---|---|---|
| S2-T1 | Terminal domain scaffold | GAP-01 | app/domains/trm/ (models, schemas, services, router), migration 0019_terminal_management | test_terminal_phase_trm.py |
| S2-T2 | Tank farm (master, gauge, strapping) | GAP-01 | trm/models.py TerminalTank | tank CRUD, stock ledger |
| S2-T3 | Terminal receipts (pipeline/ship/road) | GAP-01 | trm/services.py | receipt creates ledger entry |
| S2-T4 | Gantry and loading authorisation | GAP-01 | trm/services.py; link to existing log/TerminalLoading | loading auth + batch record |
| S2-T5 | Weighbridge (gross/tare/net) | GAP-01 | trm/models.py WeighbridgeRecord | weight-based volume reconciliation |
| S2-T6 | Terminal stock ledger | GAP-01 | trm/services.py | opening + receipts - dispatches = closing |
| S2-T7 | Safety (permits, checklists) | GAP-01 | trm/models.py PermitToWork | permit workflow |
| S2-T8 | Register trm router in main.py | GAP-01 | app/main.py | full regression 104+ tests |

---

## Sprint 3 — Fleet Registry & Logistics Completion (LOG)
**Exit condition:** Full trip lifecycle from fleet assignment to delivery proof.

| Task | Gap | SRS | Files to change | Tests required |
|---|---|---|---|---|
| S3-T1 | Fleet registry | GAP-02 | migration 0020_fleet_registry, log/models.py Transporter, TankTruck, Driver | test_logistics_phase4.py extended |
| S3-T2 | Vehicle/driver assignment on trips | GAP-02 | log/services.py | trip requires valid vehicle + driver |
| S3-T3 | Seal verification at receipt | LOG-04 | log/services.py | seal mismatch raises tamper exception |
| S3-T4 | Delivery proof (dips, acknowledgment) | LOG-05 | log/models.py ProofOfDelivery | POD required before trip close |
| S3-T5 | Freight rates and transporter invoice | GAP-11 | log/models.py FreightRate, FreightInvoice | freight reconciliation |
| S3-T6 | Receipt-to-indent linkage | GAP-30 | station/models.py FuelReceipt (add indent_id, loading_id) | RET-13 acceptance test |

---

## Sprint 4 — Retail Completion (RET)
**Exit condition:** RET-01 to RET-20 all IMPLEMENTED or NOT_IN_SCOPE.

| Task | Gap | SRS | Files to change | Tests required |
|---|---|---|---|---|
| S4-T1 | Wet-stock management | GAP-04 | migration 0021_wet_stock, station/models.py WetStockReconciliation | daily dip vs book test |
| S4-T2 | Calibration certificates at station | GAP-05 | station/models.py CalibrationRecord | expiry alert test |
| S4-T3 | Price sync (enterprise → station) | RET-16 | prc/services.py price_notification; station/services.py apply_price_notice | price change propagation test |
| S4-T4 | Station KPIs (throughput, loss trend) | RET-20 | anl/services.py station_kpis | KPI calculation test |
| S4-T5 | Offline mode (PWA + sync endpoint) | GAP-06 | frontend: service worker; backend: POST /stations/{id}/sync | sync conflict test |

---

## Sprint 5 — Notifications (PLT-05)
**Exit condition:** All P1/P2 alert triggers send notifications; preferences configurable.

| Task | Gap | SRS | Files to change | Tests required |
|---|---|---|---|---|
| S5-T1 | Notification model + service | GAP-03 | migration 0022_notifications, platform/models.py Notification | notification creation test |
| S5-T2 | Email dispatch (provider-agnostic) | GAP-03 | platform/services.py NotificationService | mock email send test |
| S5-T3 | Wire dry-out alerts | PLT-05 | ind/services.py dry_out_alerts → NotificationService | dry-out triggers notification |
| S5-T4 | Wire expiry alerts | PLT-05 | station/services.py compliance expiry → NotificationService | expiry alert test |
| S5-T5 | Wire credit breach alerts | PLT-05 | ind/services.py credit_check → NotificationService | credit block notification test |
| S5-T6 | In-app notification endpoint | PLT-05 | platform/router.py GET /notifications | frontend notification bell |

---

## Sprint 6 — Crude, Refinery & Trade Completion
**Exit condition:** CRD, REF, TRD gaps closed to IMPLEMENTED or PARTIAL with documented blockers.

| Task | Gap | SRS | Files to change | Tests required |
|---|---|---|---|---|
| S6-T1 | Crude contracts | GAP-15 | migration 0023_crude_contracts, ref/models.py CrudeContract | contract-cargo linkage test |
| S6-T2 | Cargo documents | GAP-16 | ref/models.py (link Document to CrudeCargo) | document attachment test |
| S6-T3 | Crude tankage at refinery | GAP-17 | migration 0024_crude_tankage, ref/models.py CrudeTank | crude inventory ledger test |
| S6-T4 | Shipment tracking | GAP-11 | ref/models.py Shipment; link to TradeDeal | shipment lifecycle test |
| S6-T5 | Trade finance (LC) | GAP-12 | ref/models.py LetterOfCredit | LC utilisation + expiry test |
| S6-T6 | Multi-currency on deals | GAP-13 | ref/models.py TradeDeal (add currency, fx_rate) | FX exposure test |
| S6-T7 | Production planning | GAP-18 | ref/models.py ProductionPlan | plan vs actual test |

---

## Sprint 7 — Finance & Network Completion
**Exit condition:** FIN-07/08, NET-08, QHS-03/04/06 closed.

| Task | Gap | SRS | Files to change | Tests required |
|---|---|---|---|---|
| S7-T1 | Bank reconciliation | GAP-21 | migration 0025_bank_reconciliation, fin/models.py BankStatementLine | matching + unmatched queue test |
| S7-T2 | Partner offboarding | GAP-22 | net/models.py (offboarding_status), net/services.py | suspension + settlement test |
| S7-T3 | Calibration schedules (QHS-03) | GAP-07 | migration 0026_calibration_schedules | schedule + expiry alert test |
| S7-T4 | HSE incidents (QHS-04) | GAP-08 | migration 0027_hse_incidents, new qhs/ domain | incident + corrective action test |
| S7-T5 | Regulatory mapping (QHS-06) | GAP-10 | qhs/models.py RegulatoryRequirement | jurisdiction config test |
| S7-T6 | Indent approval matrix wiring | GAP-31 | ind/services.py → workflow/services.py | approval threshold test |

---

## Sprint 8 — Analytics Completion & Production Hardening
**Exit condition:** All ANL requirements IMPLEMENTED; production readiness checklist complete.

| Task | Gap | SRS | Files to change | Tests required |
|---|---|---|---|---|
| S8-T1 | Control tower endpoint | GAP-23 | anl/services.py control_tower; GET /analytics/control-tower | network-wide summary test |
| S8-T2 | Feature flags / per-tenant toggles | GAP-26 | migration 0028_feature_flags, platform/models.py FeatureFlag | toggle enforcement test |
| S8-T3 | Integration layer scaffold | GAP-24 | migration 0029_integration_layer, platform/models.py IntegrationEndpoint | webhook dispatch test |
| S8-T4 | Localisation (i18n + multi-currency) | GAP-25 | frontend i18n; settings.py currency config | currency formatting test |
| S8-T5 | Performance testing | NFR | k6 or locust scripts | p95 < 500ms at 100 concurrent users |
| S8-T6 | Security penetration test | SRS §11 | external tooling | no critical findings |
| S8-T7 | Backup restoration test | SRS §10 | pg_dump + restore runbook | restore verified |

---

## Immediate Next Actions (before Sprint 1)

1. Fix corrupted `docs/REQUIREMENT_TRACEABILITY_MATRIX.md` — **DONE** (this file replaces it)
2. Commit Sprint 0 audit documents — **PENDING**
3. Confirm with product owner: which sprint to start first (recommendation: Sprint 1 security, then Sprint 2 TRM)
4. Confirm open decisions from SRS §15.2 before Sprint 6 (geography, anchor customer, tax jurisdiction)
