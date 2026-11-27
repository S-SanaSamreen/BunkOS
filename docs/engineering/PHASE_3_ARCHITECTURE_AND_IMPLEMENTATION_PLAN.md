# Phase 3 — Commercial Operations Architecture & Implementation Plan

**Target:** BunkOS Multi-Tenant Petroleum Platform  
**Scope:** B2B Fleet Management, Fuel Cards, Bulk Industrial Supply Contracts, Real-Time Dispense Authorizations, Immutable B2B Ledger, and Live Enterprise / Customer Portals (`/enterprise`, `/customer`).

---

## 1. Domain Architecture (`com` — Commercial Operations)

### Core Entities & PostgreSQL Tables
1. `b2b_accounts`: Corporate/fleet customer accounts (`account_code`, `company_name`, `tax_id`, `credit_limit`, `current_balance`, `billing_cycle_days`, `status`).
2. `fleet_vehicles`: Commercial vehicles under a B2B account (`registration_number`, `vehicle_type`, `allowed_product_codes`, `monthly_limit_litres`, `status`).
3. `fuel_cards`: Physical/virtual fleet cards linked to an account & optional vehicle (`card_number`, `daily_limit_amount`, `status`).
4. `bulk_supply_contracts`: Direct industrial/commercial bulk supply contracts (`contract_number`, `product_id`, `committed_volume_kl`, `contracted_rate_per_litre`, `valid_from`, `valid_to`, `status`).
5. `fleet_dispense_authorizations`: Real-time fleet fueling authorizations & captures (`auth_code`, `account_id`, `vehicle_id`, `card_id`, `node_id`, `product_id`, `quantity_litres`, `unit_price`, `total_amount`, `status`).
6. `b2b_ledger_entries`: Append-only financial ledger for B2B accounts, protected by PostgreSQL `prevent_ledger_tampering()` trigger.

### Security & Tenant Isolation
- All 6 tables enforce `FORCE ROW LEVEL SECURITY` with `bunkos_app` tenant isolation policies (`tenant_id = current_setting('app.current_tenant_id', true)::uuid`).
- All monetary and volume columns use `Numeric(18, 4)` and `Decimal`.

---

## 2. API & Frontend Workspaces
- **Commercial Operations API (`/api/v1/commercial-ops/*`)**: Account onboarding, vehicle/card management, bulk contracts, dispense authorization/capture, and B2B ledger settlement.
- **Enterprise Summary API (`/api/v1/enterprise/*`)**: Live aggregation of `BusinessUnit`, `LegalEntity`, `Region`, `Node`, and `PartnerRelationship` counts and node directory.
- **Frontend `/customer`**: Interactive B2B Fleet & Commercial Portal.
- **Frontend `/enterprise`**: Live Enterprise Hierarchy & Network Topology view.
