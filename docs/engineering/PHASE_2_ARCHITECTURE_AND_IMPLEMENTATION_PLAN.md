# Phase 2 — Distribution Network: Architecture & Implementation Plan

**Project:** BunkOS — Multi-Tenant Petroleum Value Chain SaaS Platform  
**Phase:** 2 — Distribution Network  
**Status:** In Progress  
**Author:** Antigravity Autonomous Agent  
**Prerequisites:** Phase 0 (Platform Foundation) and Phase 1 (Retail Station Operations) Complete and Accepted  

---

## 1. Executive Summary & Objective

Phase 2 establishes the **Distribution Network** layer of BunkOS. It models the commercial, hierarchical, logistical, and financial relationships connecting Oil Marketing Companies (OMCs), distributors, dealers, and sub-dealers across downstream petroleum distribution.

The implementation directly satisfies:
* **NET (§5.9):** Dealer, distributor, and sub-dealer network, onboarding, agreements, territory, and credit profiles.
* **PRC (§5.7):** Price build-up, effective-dated revisions, jurisdiction/product tax rules (versioned data, not hardcoded), dealer margins, and volume rebate schemes.
* **IND (§5.8):** End-to-end indent lifecycle (`INDENT` ➔ `VALIDATION` ➔ `CREDIT_CHECK` ➔ `ALLOCATION` ➔ `APPROVAL` ➔ `DISPATCH_ORDER` ➔ `LOADING` ➔ `IN_TRANSIT` ➔ `RECEIVED` ➔ `INVOICED` ➔ `CLOSED`), quota allocation, shortage management, and automated station dry-out alerts.
* **FIN (§5.10 - Phase 2 Scope):** Party ledgers, commercial invoice generation from dispatches, payment matching, credit utilization, and bank guarantee tracking.

---

## 2. Requirement Mapping

| SRS ID | Requirement Name | Key Implementation Scope | Target Domain / Module |
| :--- | :--- | :--- | :--- |
| **NET-01** | Partner Onboarding | KYC document tracking, agreement setup, and activation lifecycle | `domains/net/services.py` |
| **NET-02** | Network Structure | Multi-tier dealer/distributor/sub-dealer links with effective dating | `domains/net/models.py` |
| **NET-03** | Agreements | Product scope, contract validity, renewal terms, penalty terms | `domains/net/models.py` |
| **NET-04** | Credit Profile | Credit limits, payment terms, security deposits, bank guarantees | `domains/net/models.py` |
| **NET-05** | Partner Performance | Volume metrics, payment compliance, audit scores, loss ratios | `domains/net/services.py` |
| **NET-06** | Territory Management | Catchment mapping linking regional territories to dealer nodes | `domains/net/models.py` |
| **NET-07** | Sub-dealer Operations| Sub-dealer indents on distributors, stock allocations, and party ledger | `domains/ind/services.py` |
| **NET-08** | Offboarding | Suspension, termination, inventory settlement, and credit closure | `domains/net/services.py` |
| **PRC-01** | Price Build-up | Base rate + freight + dealer margin + excise/VAT/GST + cess + discount | `domains/prc/models.py` |
| **PRC-02** | Price Revision | Periodic timestamped price revisions with effective-date scheduling | `domains/prc/services.py` |
| **PRC-03** | Station Selling Price| Sync with Phase 1 station prices; historical pricing preservation | `domains/prc/services.py` |
| **PRC-04** | Tax Rules | Configurable tax rates by product & state jurisdiction (versioned rows) | `domains/prc/models.py` |
| **PRC-05** | Margin Schedules | Tiered volume slabs and dealer commission schedules | `domains/prc/models.py` |
| **PRC-06** | Schemes & Rebates | Incentives, volume rebates, eligibility, and settlement accruals | `domains/prc/models.py` |
| **IND-01** | Indent Creation | Dealer/distributor manual indents & automated low-stock triggers | `domains/ind/models.py` |
| **IND-02** | Indent Validation | Tank ullage check, min/max order batching, product eligibility | `domains/ind/services.py` |
| **IND-03** | Quota Allocation | Allocation against regional depot quotas, shortage prioritization | `domains/ind/services.py` |
| **IND-04** | Credit & Payment Check| Real-time validation of credit limit, outstanding, and guarantees | `domains/ind/services.py` |
| **IND-05** | Approval Matrix | Multi-level approval matrix based on value, volume, and credit tier | `domains/ind/services.py` |
| **IND-06** | Order Changes | Amendments, splits, cancellations with mandatory reason and audit | `domains/ind/services.py` |
| **IND-07** | Dry-Out Alerts | Run-out time projections from sales rates vs current tank dips | `domains/ind/services.py` |
| **FIN-01** | Party Ledger | Traceable party ledger of invoices, receipts, debit/credit notes | `domains/fin/models.py` |
| **FIN-02** | Commercial Invoicing | Tax invoice generation from dispatch orders with tax breakdown | `domains/fin/services.py` |
| **FIN-03** | Commercial Payments | Prepayment, advance, and bank transfer matching against invoices | `domains/fin/services.py` |
| **FIN-04** | Credit Management | Real-time exposure calculation, aging buckets, overdue blocking | `domains/fin/services.py` |
| **FIN-05** | Guarantees & Deposits| Bank guarantees & cash deposits tracking with expiry alerting | `domains/fin/models.py` |

---

## 3. Database Architecture & ER Design

All entities extend `app.core.database.Base` with UUID primary keys and mandatory `tenant_id` foreign keys with `CASCADE` and explicit indexes for Row-Level Security.

### 3.1 Network Domain (`app/domains/net/models.py`)
1. **`PartnerAgreement`**: Contract governing a dealer/distributor relationship.
   * `id`, `tenant_id`, `relationship_id` (FK to `partner_relationships.id`), `agreement_number`, `agreement_type`, `validity_start`, `validity_end`, `status`, `product_scope` (ARRAY of UUIDs), `terms_and_conditions`.
2. **`CreditProfile`**: Credit and payment policy for a commercial trading partner.
   * `id`, `tenant_id`, `partner_id`, `credit_limit`, `credit_days`, `temporary_enhancement_limit`, `enhancement_expiry`, `is_blocked_overdue`, `status`.
3. **`BankGuarantee`**: Bank guarantee securing petroleum credit.
   * `id`, `tenant_id`, `partner_id`, `bg_number`, `issuing_bank`, `amount`, `valid_from`, `expiry_date`, `claim_period_days`, `status`.
4. **`SecurityDeposit`**: Cash or fixed deposit held as security.
   * `id`, `tenant_id`, `partner_id`, `reference_number`, `amount`, `deposit_date`, `interest_bearing`, `status`.
5. **`TerritoryOutletMapping`**: Catchment and geographic boundary assignment.
   * `id`, `tenant_id`, `region_id`, `node_id`, `effective_from`, `effective_to`.

### 3.2 Pricing & Tax Domain (`app/domains/prc/models.py`)
1. **`PriceBuildUp`**: Itemized pricing structure for a product at a terminal/depot or retail node.
   * `id`, `tenant_id`, `product_id`, `terminal_node_id`, `base_rate_per_litre`, `freight_rate_per_litre`, `dealer_margin_per_litre`, `effective_from`, `effective_to`, `approved_by`.
2. **`TaxRule`**: Configurable statutory tax component (versioned data rows per SRS PRC-04).
   * `id`, `tenant_id`, `jurisdiction_code` (e.g. `IN-MH`, `IN-DL`), `product_id`, `tax_type` (`EXCISE`, `VAT`, `GST`, `CESS`), `rate_type` (`PERCENTAGE`, `SPECIFIC_PER_UNIT`), `rate_value`, `effective_from`, `effective_to`, `is_active`.
3. **`MarginSchedule`**: Volume-tiered dealer margin and commission schedules.
   * `id`, `tenant_id`, `product_id`, `slab_min_kl`, `slab_max_kl`, `margin_rate_per_litre`, `effective_from`, `effective_to`.
4. **`PricingScheme`**: Commercial rebate, seasonal incentive, or volume bonus.
   * `id`, `tenant_id`, `scheme_code`, `scheme_name`, `target_volume_kl`, `rebate_per_litre`, `start_date`, `end_date`, `status`.

### 3.3 Indent & Allocation Domain (`app/domains/ind/models.py`)
1. **`IndentHeader`**: Petroleum supply requisition order.
   * `id`, `tenant_id`, `indent_number`, `source_node_id` (Depot/Terminal), `destination_node_id` (Station/Sub-dealer), `partner_id`, `status` (`INDENT`, `VALIDATION`, `CREDIT_CHECK`, `ALLOCATION`, `APPROVAL`, `DISPATCH_ORDER`, `LOADING`, `IN_TRANSIT`, `RECEIVED`, `INVOICED`, `CLOSED`, `CANCELLED`), `requested_delivery_date`, `total_volume_litres`, `estimated_amount`, `workflow_instance_id`.
2. **`IndentItem`**: Product line item in an indent.
   * `id`, `tenant_id`, `indent_id`, `product_id`, `requested_quantity_litres`, `allocated_quantity_litres`, `unit_price`, `tax_amount`, `total_amount`.
3. **`AllocationQuota`**: Supply quota allocation per dealer/depot for shortage control.
   * `id`, `tenant_id`, `node_id`, `product_id`, `period_month`, `period_year`, `allocated_quota_litres`, `utilized_quota_litres`.
4. **`DryOutAlert`**: Automated alert for impending station stockouts.
   * `id`, `tenant_id`, `node_id`, `tank_id`, `product_id`, `current_stock_litres`, `daily_run_rate_litres`, `projected_hours_to_dry_out`, `severity` (`LOW`, `MEDIUM`, `HIGH`, `CRITICAL`), `status`, `triggered_at`.

### 3.4 Party Ledger & Invoicing Domain (`app/domains/fin/models.py`)
1. **`PartyLedgerEntry`**: Immutable accounting movement for commercial trading partners.
   * `id`, `tenant_id`, `partner_id`, `entry_date`, `entry_type` (`INVOICE`, `PAYMENT`, `CREDIT_NOTE`, `DEBIT_NOTE`, `ADJUSTMENT`), `document_number`, `debit_amount`, `credit_amount`, `running_balance`, `created_at`.
2. **`CommercialInvoice`**: Tax invoice generated from completed dispatches.
   * `id`, `tenant_id`, `invoice_number`, `indent_id`, `partner_id`, `invoice_date`, `due_date`, `subtotal_amount`, `tax_amount`, `total_amount`, `status` (`DRAFT`, `ISSUED`, `PAID`, `PARTIALLY_PAID`, `OVERDUE`, `CANCELLED`).
3. **`CommercialInvoiceItem`**: Invoice line items with tax breakdown.
   * `id`, `tenant_id`, `invoice_id`, `product_id`, `quantity_litres`, `unit_price`, `base_amount`, `tax_breakdown` (JSONB), `total_amount`.
4. **`CommercialPayment`**: Commercial settlement payment recording.
   * `id`, `tenant_id`, `partner_id`, `payment_number`, `payment_date`, `payment_method` (`BANK_TRANSFER`, `ADVANCE`, `CHEQUE`, `UPI`), `amount`, `reference_number`, `unallocated_amount`, `status`.

---

## 4. Tenant Isolation & PostgreSQL RLS Policies

All Phase 2 tables enforce strict Row-Level Security:
```sql
ALTER TABLE partner_agreements ENABLE ROW LEVEL SECURITY;
ALTER TABLE partner_agreements FORCE ROW LEVEL SECURITY;

CREATE POLICY tenant_isolation_partner_agreements ON partner_agreements
    FOR ALL
    TO bunkos_app
    USING (tenant_id = current_setting('app.current_tenant_id', true)::uuid)
    WITH CHECK (tenant_id = current_setting('app.current_tenant_id', true)::uuid);
```
*(Applied consistently to all 17 tables across `net`, `prc`, `ind`, and `fin`)*.

---

## 5. Implementation Task Breakdown

### Task 2.1 — Network Hierarchy, Agreements & Credit Profiles (NET)
* Models: `PartnerAgreement`, `CreditProfile`, `BankGuarantee`, `SecurityDeposit`, `TerritoryOutletMapping`.
* Migration: `0014_distribution_network.py`.
* Services: `NetworkService` (Onboarding, agreement validation, credit exposure, performance score).
* Endpoints: `/api/v1/network/agreements`, `/api/v1/network/credit-profiles`, `/api/v1/network/guarantees`.

### Task 2.2 — Pricing Engine, Tax Rules & Margin Build-Up (PRC)
* Models: `PriceBuildUp`, `TaxRule`, `MarginSchedule`, `PricingScheme`.
* Migration: `0015_pricing_and_tax.py`.
* Services: `PricingService` (Price build-up calculator, tax rate resolver by state, margin slab resolution, price revision workflow).
* Endpoints: `/api/v1/pricing/build-ups`, `/api/v1/pricing/revisions`, `/api/v1/pricing/tax-rules`, `/api/v1/pricing/margins`.

### Task 2.3 — Indents, Quota Allocation & Dry-Out Alerts (IND)
* Models: `IndentHeader`, `IndentItem`, `AllocationQuota`, `DryOutAlert`.
* Migration: `0016_indents_and_allocations.py`.
* Services: `IndentService` (Indent creation, tank ullage check, credit limit validation, quota allocation, dispatch order transition, run-out forecasting).
* Endpoints: `/api/v1/indents`, `/api/v1/indents/{indent_id}/transition`, `/api/v1/indents/dry-out-alerts`.

### Task 2.4 — Commercial Invoicing, Party Ledger & Settlements (FIN)
* Models: `PartyLedgerEntry`, `CommercialInvoice`, `CommercialInvoiceItem`, `CommercialPayment`.
* Migration: `0017_party_ledger_and_invoicing.py`.
* Immutability Triggers: `prevent_party_ledger_tampering()` trigger preventing update/delete on finalized ledger entries.
* Services: `FinanceService` (Invoice generation from dispatch, payment auto-matching, credit utilization, ledger balance).
* Endpoints: `/api/v1/finance/invoices`, `/api/v1/finance/payments`, `/api/v1/finance/party-ledger`.

### Task 2.5 — Frontend Distribution Network Workspace
* Upgrade `frontend/src/app/network/page.tsx` with:
  * Network Tiers & Active Agreements overview.
  * Live Indents pipeline (`INDENT` to `CLOSED`).
  * Price Build-up & Revision approval module.
  * Dry-out / Low stock alarm indicators.

### Task 2.6 — Automated Testing & Verification
* Automated integration test suite: `backend/tests/test_distribution_network_phase2.py`.
* Coverage for:
  * Partner agreement validation and effective-dated transitions.
  * Precision price build-up arithmetic with location/product tax rules.
  * Indent status chain transitions and credit blocking rules.
  * Quota allocation and dry-out calculation.
  * Party ledger immutability and balance verification.
  * Full regression run across Phase 0 (45 tests), Phase 1 (15 tests), and Phase 2.

---

## 6. Execution Order & Acceptance Gates

1. Write migration `0014_distribution_network.py` & implement domain models in `backend/app/domains/net/`.
2. Write migration `0015_pricing_and_tax.py` & implement domain models in `backend/app/domains/prc/`.
3. Write migration `0016_indents_and_allocations.py` & implement domain models in `backend/app/domains/ind/`.
4. Write migration `0017_party_ledger_and_invoicing.py` & implement domain models in `backend/app/domains/fin/`.
5. Implement domain services and routers in `backend/app/domains/`.
6. Run database migrations to head via `bunkos_migrator`.
7. Implement `test_distribution_network_phase2.py` and verify all tests pass.
8. Wire Next.js frontend `/network` view to API endpoints and run `npm run build`.
9. Update `EXECUTION_STATUS.md` and commit completed Phase 2.
