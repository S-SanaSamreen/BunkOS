# BunkOS — Implementation Gap Register
**Date:** 2026-12-01 | **Auditor:** Amazon Q

Priority: P1=Critical | P2=High | P3=Medium | P4=Low

---

| Gap ID | SRS IDs | Description | Business Impact | Priority | Proposed Solution | Status |
|---|---|---|---|---|---|---|
| GAP-01 | TRM-01 to TRM-09 | Terminal Management domain entirely missing — no tank farm, gantry, weighbridge, stock ledger or safety records | Cannot close the loop from terminal to station; loading authorisation has no terminal context | P1 | New domain `trm/`, migration 0018_terminal_management, router at /api/v1/terminal | OPEN |
| GAP-02 | LOG-01 | Fleet registry missing — no transporter, truck, compartment, driver or licence records | Trips cannot be properly assigned; compliance and calibration of vehicles untracked | P1 | Add fleet tables to migration 0019_fleet_registry, extend log/ domain | OPEN |
| GAP-03 | PLT-05 | Notifications entirely missing — no in-app, email, SMS or push | Dry-out alerts, credit breach, expiry alerts, shift pending — all silent; no operator awareness | P1 | Notification model + async dispatch service; provider-agnostic (email first) | OPEN |
| GAP-04 | RET-14 | Wet-stock management missing — no daily dip vs book reconciliation | Station stock integrity unverifiable without ATG or manual dip reconciliation | P2 | Add wet_stock_reconciliation table, daily reconciliation service, alert on variance | OPEN |
| GAP-05 | RET-18 | Calibration certificates missing from station domain | Dispenser legal-metrology compliance untracked; regulatory risk | P2 | Extend QHS-03 implementation to station dispensers; reuse ComplianceItem pattern | OPEN |
| GAP-06 | RET-19 | Offline mode / PWA missing | Stations in poor connectivity cannot operate; data loss risk | P2 | Service worker + IndexedDB queue in Next.js frontend; sync endpoint on backend | OPEN |
| GAP-07 | QHS-03 | Calibration and inspection schedules missing | Meters, tanks, dispensers and weighbridges have no calibration lifecycle | P2 | New calibration_schedules table; extend compliance domain | OPEN |
| GAP-08 | QHS-04 | HSE incidents and near-miss reporting missing | Safety events unrecorded; regulatory and liability risk | P2 | New incidents table in migration; HSE router and frontend page | OPEN |
| GAP-09 | QHS-05 | Environmental records missing | Sustainability metrics and emissions untracked | P3 | New environmental_records table; configurable metrics | OPEN |
| GAP-10 | QHS-06 | Regulatory mapping (per-jurisdiction library) missing | Cannot add new jurisdictions without code changes | P2 | regulatory_requirements table with country/state scope; admin UI | OPEN |
| GAP-11 | TRD-02 | Shipment tracking (vessel, berth, demurrage) missing | Trade deals have no shipment lifecycle; demurrage risk unmonitored | P2 | Add shipments table to ref domain; extend TradeDeal with shipment_id | OPEN |
| GAP-12 | TRD-04 | Trade finance (LC, bank guarantees for trade) missing | Financial exposure on import/export deals untracked | P2 | Add letters_of_credit table; extend trade deal with LC linkage | OPEN |
| GAP-13 | TRD-06 | Multi-currency (FX rates, exposure) missing | All financial records are single-currency; international trade unrepresentable | P2 | Add fx_rates table; currency field on TradeDeal and Invoice | OPEN |
| GAP-14 | TRD-05,08 | Inspection and claims (surveyor, discrepancy) missing | Cargo quantity/quality disputes have no workflow | P3 | Add claims table; link to cargo and trade deal | OPEN |
| GAP-15 | CRD-02 | Crude contracts (term/spot, Incoterms) missing | Cargo records have no contract linkage; pricing formula untracked | P2 | Add crude_contracts table; link CrudeCargo to contract | OPEN |
| GAP-16 | CRD-04 | Cargo documents (BL, CoO, certs) missing | Document management for cargoes relies on generic document service only | P2 | Link Document model to CrudeCargo; add document_type enum for cargo docs | OPEN |
| GAP-17 | REF-01 | Crude receipt and tankage missing | Crude tanks not modelled; no crude inventory ledger at refinery | P2 | Add crude_tanks table; extend ledger for crude movements | OPEN |
| GAP-18 | REF-07 | Production planning and scheduling missing | No monthly/weekly plan vs actual; dispatch schedule untracked | P3 | Add production_plans table; plan vs actual comparison service | OPEN |
| GAP-19 | REF-08 | Turnaround / shutdown calendar missing | Planned outages not modelled; supply plan impact unquantified | P3 | Add turnaround_events table; link to production plan | OPEN |
| GAP-20 | FIN-07 | Intercompany transfers missing | Multi-entity OMC structures cannot post intercompany journals | P3 | Add intercompany_transfer table; extend ledger service | OPEN |
| GAP-21 | FIN-08 | Bank reconciliation missing | Payments cannot be matched against bank statements | P2 | Add bank_statement_lines table; matching service with unmatched queue | OPEN |
| GAP-22 | NET-08 | Partner offboarding (suspension, termination) missing | No workflow to suspend or terminate a dealer/distributor and settle balances | P2 | Add offboarding_status to PartnerAgreement; settlement workflow | OPEN |
| GAP-23 | ANL-01 | Control tower (live map, network dashboard) missing | No real-time visibility of supply, stock, trips and dry-outs across network | P2 | New /analytics/control-tower endpoint; map component in /intelligence | OPEN |
| GAP-24 | PLT-06 | Integration layer (webhooks, connectors) missing | No ERP, ATG, GPS or payment gateway integration possible | P3 | integration_endpoints + integration_events tables; webhook dispatcher | OPEN |
| GAP-25 | PLT-07 | Localisation missing | Platform is English/INR only; cannot support other jurisdictions | P3 | i18n in Next.js; currency/timezone config per tenant | OPEN |
| GAP-26 | PLT-10 | Feature flags / per-tenant toggles missing | All tenants get all features; no plan-based entitlements | P3 | feature_flags table; entitlement check in require_permission | OPEN |
| GAP-27 | D-06 | Password reset flow missing | Users locked out permanently if password forgotten | P1 | Reset token table; POST /auth/forgot-password and /auth/reset-password | OPEN |
| GAP-28 | D-07 | Login throttling / account lockout missing | Brute-force attacks on auth endpoint unmitigated | P1 | failed_attempts counter on User; lockout after N attempts; rate limit middleware | OPEN |
| GAP-29 | D-08 | MFA missing | Privileged and financial roles have no second factor (SRS §11) | P1 | TOTP-based MFA; mfa_secret on User; enforce for finance/admin roles | OPEN |
| GAP-30 | RET-13 | Receipt-to-indent-to-trip linkage incomplete | Station receipts not fully linked to indent and loading records | P2 | Add indent_id and loading_id FK to FuelReceipt; enforce in receipt service | OPEN |
| GAP-31 | IND-05 | Indent approval matrix partial | Workflow engine exists but indent approval thresholds not wired to configurable rules | P2 | Wire IndentService to WorkflowService; configurable approval rules per tenant | OPEN |
| GAP-32 | BR-18 | No negative/permission-boundary tests | Test suite has no tests for wrong role, wrong tenant, invalid transitions | P2 | Add test_permissions.py and test_negative_flows.py covering all critical APIs | OPEN |
