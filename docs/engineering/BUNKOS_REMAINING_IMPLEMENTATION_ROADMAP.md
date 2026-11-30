# BunkOS – Remaining Implementation Roadmap
## Implementation Status, Gap Analysis and Agent Execution Instructions

**Product:** BunkOS – Petroleum Value Chain Platform  
**Primary Requirements Baseline:** BunkOS SRS v2.1  
**Product Reference:** BunkOS Product Requirements Document v1.0  
**Audience:** Amazon Q, Antigravity, Backend Developers, Frontend Developers, QA and Product Team  
**Document Purpose:** Establish the current implementation baseline, identify remaining work, and guide agents through a controlled implementation process.

---

# 1. IMPORTANT INSTRUCTIONS FOR AMAZON Q AND ANTIGRAVITY

This document is the working implementation roadmap for BunkOS.

The project already has an implementation baseline. Your responsibility is to inspect, verify, complete and improve the existing application.

**Do not rebuild BunkOS from scratch.**

Before modifying anything:

1. Inspect the complete repository structure.
2. Read the existing `README.md`, `AGENTS.md`, architecture documentation and developer instructions.
3. Inspect the current Git branch, commit and working-tree changes.
4. Inspect the existing database schema and Alembic migration history.
5. Review existing backend modules, APIs, services, frontend routes, dashboards and tests.
6. Compare the implementation against SRS v2.1 and this roadmap.
7. Identify what is genuinely implemented, partially implemented, missing or not verifiable.
8. Prepare an implementation plan before making changes.

Do not assume that a dashboard, route, database table, API endpoint or passing test proves that an entire business requirement is complete.

Every implementation must be mapped to its original SRS requirement ID.

Preserve all working functionality. Extend existing modules instead of creating duplicate modules or parallel workflows.

---

# 2. AUTHORITATIVE PROJECT DOCUMENTS

Use the following documents in this order of authority.

| Document | Purpose | Authority |
|---|---|---|
| BunkOS_SRS_v2.1.md | Functional requirements, business rules, roles, architecture, acceptance criteria and delivery phases | Primary requirements baseline |
| BunkOS_Product_Requirements_Document.docx | Detailed product interpretation, workflows, module descriptions, dependencies and traceability | Product reference |
| Implementation and Testing Report | Describes the reported current implementation and test results | Implementation evidence to verify |
| This Roadmap | Guides the remaining implementation and agent execution | Execution guidance |

## Important source rules

- SRS v2.1 is the primary requirements authority.
- The PRD must not silently introduce new mandatory functionality that is absent from the SRS.
- Product-owner requirements described in this roadmap must be treated as additional product decisions requiring confirmation where they are not already covered by the SRS.
- If two documents appear inconsistent, identify the discrepancy and request a decision.
- Do not silently change SRS requirement IDs, business rules or acceptance criteria.
- Do not invent statutory, tax, financial or petroleum-industry rules.

---

# 3. BUNKOS PRODUCT SCOPE

BunkOS is a multi-tenant SaaS platform that digitizes the petroleum value chain.

The product covers:

1. Crude sourcing and cargo management.
2. Refinery operations and product management.
3. Import, export and petroleum trade.
4. Terminals and depot operations.
5. Transportation and logistics.
6. OMC enterprise management.
7. Pricing and taxation.
8. Indents and product allocation.
9. Main distributors and sub-dealers.
10. Retail fuel stations.
11. Fleet and industrial customers.
12. Finance, credit and settlement.
13. Quality, HSE and compliance.
14. Product traceability and recall.
15. Analytics and platform services.

The central product principle is:

**End-to-end reconciliation of quantity, quality and money.**

Every petroleum movement must be traceable through custody-transfer records. Every invoice, payment, credit decision and settlement must be connected to the relevant commercial and physical movement.

BunkOS does not replace refinery control systems, ERP or accounting systems. It integrates with and reconciles against them.

---

# 4. SRS BASELINE

The following scope is defined by SRS v2.1.

| Area | SRS Baseline |
|---|---:|
| Logical planes | 5 |
| Organisational layers | 9 |
| Role templates | 32 |
| Functional modules | 15 |
| Functional requirements | 129 |
| Business rules | 24 |
| Acceptance criteria | 15 |
| Delivery phases | 7 |
| Pilot gate | After Phase 2 |

## 4.1 Five logical planes

| Plane | Purpose | Primary users |
|---|---|---|
| Control Plane | Tenant management, platform users, plans, feature flags, support and platform audit | SaaS/platform team |
| Enterprise Plane | Enterprise planning, pricing, allocation, network, finance, compliance and analytics | OMC, refiner and trader head office |
| Network Plane | Terminals, depots, pipelines, logistics, distributor and sub-dealer operations | Network users |
| Station Plane | Retail station operations | Dealer/Owner, Station Manager, Pump Attendant |
| Customer Plane | Self-service for fleet, industrial and retail customers | External customers |

## 4.2 Nine organisational layers

1. Platform
2. Enterprise
3. Refinery
4. Trade
5. Terminal
6. Logistics
7. Distribution
8. Retail
9. Customer

## 4.3 Thirty-two SRS role templates

### Platform
1. Platform Super Admin
2. Support Agent
3. Platform Auditor

### Enterprise
4. Enterprise Admin
5. Regional / Zonal Head
6. Territory / Sales Officer
7. Supply Chain Planner
8. Pricing Manager
9. Finance Controller
10. Credit Controller
11. Compliance and HSE Officer
12. Internal Auditor

### Refinery
13. Refinery Manager
14. Planning and Scheduling Engineer
15. Yield / Mass-Balance Accountant
16. Lab Analyst

### Trade
17. Trade Manager
18. Shipping Coordinator
19. Customs and Documentation Officer
20. Treasury / LC Officer

### Terminal
21. Terminal Manager
22. Gantry / Weighbridge Operator

### Logistics
23. Transporter / Fleet Owner
24. Dispatcher
25. Driver

### Distribution
26. Main Distributor
27. Sub-Dealer

### Retail
28. Dealer / Owner
29. Station Manager
30. Pump Attendant

### Customer
31. Fleet Manager / Industrial Buyer
32. Credit Customer / Retail Consumer

These are the SRS role templates. Additional roles may be proposed during product design, but must not be added to the authoritative role catalogue without approval.

---

# 5. CURRENT IMPLEMENTATION STATUS – REPORTED BASELINE

The implementation report dated 27 November 2026 describes the following implementation.

**Important:** These are reported implementation claims. They are not independent confirmation that every associated SRS requirement is complete.

The agents must verify the actual repository before assigning final completion status.

## 5.1 Reported technology stack

| Layer | Reported technology |
|---|---|
| Backend | Python / FastAPI |
| Frontend | Next.js 16 |
| Frontend language | TypeScript |
| Styling | Tailwind CSS |
| Database | PostgreSQL 16 |
| ORM | SQLAlchemy 2 |
| Migrations | Alembic |
| Testing | Automated backend tests and frontend build |
| Branch | dev |
| Reported Git HEAD | 0b80ce4 |
| Reported database revision | 0017b_fix_blend_pct |

Do not assume these values are still current. Verify the active repository and database.

## 5.2 Reported engineering results

The implementation report claims:

- 104/104 automated tests passing.
- Zero frontend build errors.
- Eleven frontend routes.
- Production frontend build verified.
- Database migrations implemented.
- Five logical planes represented.
- Fifteen functional modules represented in the product scope.
- Phases 0–6 marked complete within the report's implementation scope.

These metrics must be independently reproduced.

A passing test suite does not establish complete functional coverage of all 129 SRS requirements.

## 5.3 Reported frontend routes

The implementation report lists:

- `/login`
- `/control`
- `/enterprise`
- `/network`
- `/station`
- `/customer`
- `/logistics`
- `/refinery`
- `/intelligence`
- `/`
- `/_not-found`

Inspect the actual route tree and determine whether every route is functional, permission-protected and connected to real backend data.

A route existing does not prove that its complete workspace is implemented.

## 5.4 Reported Phase 0 – Platform Foundation

The report claims implementation of:

- Repository and development environment setup.
- PostgreSQL database foundation.
- Tenant hierarchy.
- Trading partner relationships.
- Identity and authentication.
- Role-based access control.
- Master data and units of measurement.
- Quantity and financial ledgers.
- Workflow and approval engine.
- Audit and document services.
- Next.js workspace shell.

Reported security and data-integrity capabilities include:

- PostgreSQL row-level security.
- Restricted database role.
- Transaction-local tenant context.
- Argon2id password hashing.
- JWT access tokens.
- Opaque rotating refresh tokens.
- Append-only ledger protections.
- Double-entry journal balancing.
- API permission checks.

**Remaining action:** Verify the actual security implementation, tenant isolation, refresh-token rotation, audit coverage and financial-ledger invariants.

## 5.5 Reported Phase 1 – Retail Station Operations

The report claims implementation of:

- Station assets.
- Dispensers, nozzles and tanks.
- Station pricing.
- Shift lifecycle.
- Opening and closing readings.
- Meter validation.
- Daily sales summaries.
- Shift verification and closure.
- Controlled corrections.
- Cash variance thresholds.
- Fuel delivery receipts.
- Tank and ledger integration.
- Local credit accounts.
- Credit limits and transactions.
- Ageing.
- Licences and permits.
- Compliance alerts.
- Maintenance requests.
- Maintenance workflows.
- Station audits.

The report maps selected capabilities to RET-01 through RET-12.

**Remaining action:** Verify all RET-01 through RET-20 requirements, including later requirements that may not be covered by the initial retail implementation.

## 5.6 Reported Phase 2 – Distribution Network

The report claims implementation of:

- Partner agreements.
- Credit profiles.
- Bank guarantees.
- Security deposits.
- Territory and outlet mapping.
- Pricing build-ups.
- Taxes and margins.
- Commercial schemes.
- Indents.
- Validation.
- Credit checks.
- Allocation.
- Approvals.
- Dry-out alerts.
- Party ledgers.
- Invoices.
- Payments.

**Remaining action:** Verify every NET, PRC, IND and FIN requirement, including complete workflow behaviour and tenant boundaries.

## 5.7 Reported Phase 3 – Commercial Operations

The report claims implementation of:

- B2B accounts.
- Fleet vehicles.
- Fuel cards.
- Bulk supply contracts.
- Dispense authorisation.
- B2B ledger.
- Enterprise summary.
- Network topology.

**Remaining action:** Verify the complete customer and commercial requirements, including customer access, statements, orders, invoices, permissions and optional integrations.

## 5.8 Reported Phase 4 – Supply and Logistics

The report claims implementation of:

- Terminal loading.
- Tanker trip orders.
- Dispatch.
- Custody transfer.
- Handover.
- Dip records.
- Temperature records.
- Density records.
- Seal records.
- Transit-loss reconciliation.
- Investigation notes.

**Remaining action:** Verify all terminal and logistics requirements, including the complete receipt and exception workflows.

## 5.9 Reported Phase 5 – Refinery and Trade

The report claims implementation of:

- Crude cargo nomination and tracking.
- Refinery processing runs.
- Product yields.
- Mass-balance variance.
- Product batches.
- Quality gates.
- Trade deals.
- Customs entries.
- Batch genealogy.
- Forward and backward traceability.
- Hold and recall propagation.

**Remaining action:** Verify every CRD, REF, TRD, TRC and QHS requirement. Confirm the correctness of quantity, quality, batch and mass-balance calculations.

## 5.10 Reported Phase 6 – Intelligence

The report claims implementation of:

- Loss summaries.
- Outlier detection.
- Meter-to-sales anomaly detection.
- Seven-day rolling demand forecasts.
- Margin analytics.
- Dealer scorecards.
- Natural-language query intent routing.
- JSON and CSV report generation.

**Remaining action:** Verify analytical correctness, data permissions, forecast quality, anomaly behaviour and export security.

---

# 6. BASELINE DISCREPANCIES THAT MUST BE RESOLVED

Before continuing feature development, inspect the following discrepancies.

## 6.1 Phase numbering discrepancy

The SRS roadmap defines:

| SRS Phase | Intended scope |
|---|---|
| Phase 0 | Foundation |
| Phase 1 | Retail stations |
| Phase 2 | Distribution network |
| Phase 3 | Terminals and logistics |
| Phase 4 | Customers and ecosystem |
| Phase 5 | Refinery and trade |
| Phase 6 | Intelligence |

The implementation report uses different labels for some middle phases.

**Instruction:** Use original SRS requirement IDs and the SRS phase definitions as the source of truth. Do not rely on implementation-report phase numbering.

## 6.2 Migration history

The report references 17 migrations and also identifies a revision named `0017b_fix_blend_pct`.

Inspect:

- Complete Alembic revision history.
- Parent revision relationships.
- Current database revision.
- Whether all migrations are applied.
- Whether migration branches or duplicate revisions exist.
- Whether a clean database can be created from the migration chain.

Do not modify already-applied migrations. Create a new migration for required schema changes.

## 6.3 Analytics endpoint count

The report lists ten analytics endpoint rows but claims twelve analytics router endpoints.

Inspect the actual API routes and produce an accurate endpoint inventory.

## 6.4 Requirement coverage

Selected requirement IDs mapped to implementation do not establish complete module coverage.

Verify all 129 functional requirements individually.

## 6.5 Authentication

Verify:

- Access-token validation.
- Refresh-token rotation.
- Refresh-token revocation.
- Session invalidation.
- Password reset.
- Login throttling.
- MFA requirements.
- SSO requirements.
- Privileged-role protection.
- Token expiry and renewal.
- Tenant and role validation on every protected API.

## 6.6 Production readiness

The report does not independently establish:

- Penetration-test completion.
- Formal UAT approval.
- Load and soak testing.
- Backup restoration testing.
- Disaster-recovery readiness.
- Incident-response procedures.
- Monitoring and alerting coverage.
- Production go-live approval.

Track these separately.

---

# 7. FIRST PRIORITY – COMPLETE REPOSITORY AUDIT

**Do not begin large-scale feature development until this audit is complete.**

Amazon Q and Antigravity must inspect the existing application and produce a requirement-level implementation assessment.

## 7.1 Audit every SRS requirement

Audit:

- All 129 functional requirements.
- All 24 business rules.
- All 15 acceptance criteria.
- All 32 role templates.
- All 5 logical planes.
- All 9 organisational layers.
- All 15 functional modules.
- All stated integration requirements.
- All non-functional requirements.
- All security and compliance requirements.

## 7.2 Required verification chain

For every functional requirement, inspect the complete implementation chain:

1. Database tables and relationships.
2. Database constraints.
3. Alembic migrations.
4. Backend models and schemas.
5. Domain services and business logic.
6. API endpoints.
7. Authentication and authorization.
8. Tenant and organisational scope.
9. Frontend pages and components.
10. User actions and workflow transitions.
11. Notifications and audit records.
12. Automated tests.
13. Negative and permission tests.
14. Acceptance evidence.

A requirement should not be marked implemented merely because one part of this chain exists.

## 7.3 Standard status values

Use only the following statuses:

| Status | Meaning |
|---|---|
| IMPLEMENTED | Complete and verified against the requirement |
| PARTIAL | Some required behaviour exists, but gaps remain |
| MISSING | No implementation found |
| NOT VERIFIED | Implementation appears to exist but evidence is insufficient |
| BLOCKED | Cannot proceed due to a dependency or unresolved decision |
| NOT IN SCOPE | Explicitly excluded or optional and not approved |

## 7.4 Mandatory audit deliverables

Create these files:

### `docs/REQUIREMENT_TRACEABILITY_MATRIX.md`

Include:

- SRS requirement ID.
- Requirement description.
- Module.
- SRS phase.
- Database implementation.
- Backend implementation.
- API endpoint.
- Permission requirements.
- Frontend implementation.
- Test coverage.
- Evidence.
- Current status.
- Remaining work.

### `docs/IMPLEMENTATION_GAP_REGISTER.md`

Include:

- Gap ID.
- Related requirement IDs.
- Description.
- Business impact.
- Technical impact.
- Priority.
- Dependencies.
- Proposed solution.
- Owner.
- Status.

### `docs/BASELINE_VERIFICATION_REPORT.md`

Include:

- Git branch and commit.
- Working-tree status.
- Technology versions.
- Database revision.
- Migration history.
- Backend test results.
- Frontend build results.
- Route inventory.
- API inventory.
- Security verification.
- Identified discrepancies.
- Overall baseline conclusion.

### `docs/AGENT_EXECUTION_PLAN.md`

Include:

- Ordered implementation tasks.
- Dependencies.
- Related requirement IDs.
- Files expected to change.
- Tests required.
- Risks.
- Completion criteria.

---

# 8. MODULE-BY-MODULE REMAINING IMPLEMENTATION AUDIT

The following are audit targets, not assertions that these features are missing.

Inspect the existing implementation and mark each requirement according to the evidence.

## 8.1 RET – Retail Station Operations

**SRS requirements: RET-01 to RET-20**

Verify:

- Station configuration.
- Dispensers, nozzles and tanks.
- Shift lifecycle.
- Meter readings.
- Reading validation.
- Corrections and verification.
- Sales reconciliation.
- Fuel inventory.
- Fuel receipts.
- Station credit.
- Compliance documents.
- Maintenance.
- Station audits.
- Linked receipts.
- Wet-stock management.
- Optional device integration.
- Price synchronisation.
- Non-fuel and new-energy products.
- Calibration.
- Offline mode.
- Station KPIs.

Special attention:

- Nozzle counts must not be hard-coded.
- Quantity must derive from valid meter movements.
- Stock must derive from movements and approved adjustments.
- Finalized records must not be silently edited.
- Receipt quantities must distinguish ordered, delivered and received quantities.
- Offline records must synchronise safely.
- Manual readings must remain available as a fallback where device integration is unavailable.

## 8.2 CRD – Crude Sourcing and Cargo Management

**SRS requirements: CRD-01 to CRD-07**

Verify:

- Crude catalogue.
- Contracts.
- Cargo records.
- Cargo documents.
- Cargo tracking.
- Cargo receipt.
- Domestic crude handling.

Special attention:

- Bill-of-lading quantities.
- Shore receipt quantities.
- Quality certificates.
- Cargo documentation.
- Quantity and quality differences.
- Custody-transfer records.
- Cargo claims and reconciliation.

## 8.3 REF – Refinery Operations

**SRS requirements: REF-01 to REF-10**

Verify:

- Refinery configuration.
- Crude and product planning.
- Processing runs.
- Production records.
- Yield calculations.
- Mass balance.
- Blending.
- Product batches.
- Quality and laboratory records.
- Product release.
- Refinery inventory.
- Period close.
- Optional integration boundaries.

Special attention:

- Yield and mass-balance calculations.
- Product quantity and quality.
- Blend percentages.
- Batch genealogy.
- Product release controls.
- Reconciliation between refinery records and external systems.

BunkOS must record and reconcile refinery information. It must not become a replacement for DCS or SCADA control systems.

## 8.4 TRD – Trade Management

**SRS requirements: TRD-01 to TRD-08**

Verify:

- Trade counterparties.
- Trade deals.
- Contract terms.
- Shipment records.
- Shipping coordination.
- Customs documentation.
- Letters of credit and treasury.
- Trade settlement and exposure.

Special attention:

- Contract validity.
- Incoterms.
- Cargo linkage.
- Customs documentation.
- Financial exposure.
- Demurrage and claims where required by the approved scope.

## 8.5 TRM – Terminal Management

**SRS requirements: TRM-01 to TRM-09**

Verify:

- Terminal configuration.
- Tank and product stock.
- Terminal receipts.
- Loading authorisation.
- Gantry operations.
- Weighbridge records.
- Loading quantity.
- Temperature and density.
- Seal records.
- Quality controls.
- Terminal reconciliation.
- Terminal operational exceptions.

Special attention:

- Loading authorisation.
- Product and batch linkage.
- Tank stock reconciliation.
- Loading and weighbridge evidence.
- Custody-transfer accuracy.
- Operator-level permissions.

## 8.6 LOG – Logistics Management

**SRS requirements: LOG-01 to LOG-10**

Verify:

- Transporter and fleet management.
- Vehicle and driver records.
- Trip creation.
- Dispatch.
- Trip tracking.
- Delivery confirmation.
- Proof of delivery.
- Seal verification.
- Transit loss and gain.
- Freight and logistics settlement.

Special attention:

- Trip lifecycle.
- Vehicle and driver assignment.
- Loading and delivery records.
- GPS or telematics integration where approved.
- Delivery proof.
- Transit-loss investigation.
- Duplicate or replayed delivery events.

## 8.7 PRC – Pricing Management

**SRS requirements: PRC-01 to PRC-06**

Verify:

- Product pricing.
- Price build-up.
- Tax configuration.
- Dealer and distributor margins.
- Schemes and discounts.
- Price approval.
- Price publication.
- Effective dates.
- Price history.
- Station price synchronisation.

Special attention:

- Historical transactions must retain the price and tax rules applicable at their transaction time.
- Price changes must have controlled effective dates.
- Approval and publication must be auditable.
- Do not hard-code statutory tax rates.

## 8.8 IND – Indent and Allocation Management

**SRS requirements: IND-01 to IND-08**

Verify:

- Indent creation.
- Indent validation.
- Product availability.
- Credit validation.
- Allocation.
- Allocation approval.
- Partial allocation.
- Dispatch linkage.
- Dry-out monitoring.
- Indent lifecycle and exceptions.

Special attention:

- An indent must be linked to the correct customer, dealer or distributor.
- Allocation must respect availability and applicable credit rules.
- Partial allocations must be traceable.
- Dispatch must connect to the approved allocation.
- Dry-out alerts must use configured stock and demand rules.

## 8.9 NET – Network and Partner Management

**SRS requirements: NET-01 to NET-08**

Verify:

- Partner onboarding.
- Partner KYC.
- Contracts.
- Tenant relationships.
- Territory and outlet mapping.
- Main distributor and sub-dealer relationships.
- Partner lifecycle.
- Appointment and termination.
- Partner performance.
- Contract-based data sharing.

Special attention:

- Each independent enterprise or dealer/distributor business must have the correct tenant boundary.
- Partner relationships must have validity periods and contract scope.
- Data visibility must follow relationship and permission rules.
- A party must not access unrelated partner records.
- Organisational hierarchy must be configurable.

## 8.10 FIN – Finance and Credit Management

**SRS requirements: FIN-01 to FIN-09**

Verify:

- Financial accounts and ledgers.
- Customer credit profiles.
- Credit limits.
- Guarantees and deposits.
- Receivables and ageing.
- Invoices.
- Payment allocation.
- Payment reversal and adjustments.
- Credit and debit notes.
- Settlement.
- Reconciliation.
- ERP integration.
- Optional bank and payment integrations.
- Financial reporting.

Special attention:

- Financial postings must balance.
- Financial records must remain auditable.
- Settled or invoiced records must not be silently changed.
- Reversals must reference original transactions.
- Payment allocation must be traceable.
- Financial operations must enforce role and approval requirements.

## 8.11 CUS – Customer Management

**SRS requirements: CUS-01 to CUS-06**

Verify:

- Customer accounts.
- Fleet and industrial customer profiles.
- Vehicles and fuel cards.
- Customer orders.
- Dispense authorisation.
- Customer transactions.
- Statements and invoices.
- Customer portal access.
- Notifications.
- Customer APIs.
- Optional integrations.

Special attention:

- Customers must see only their own authorised data.
- Fleet and industrial customer permissions must be separated from enterprise permissions.
- Fuel-card and vehicle authorisation must be auditable.
- Retail consumer functionality must follow the approved scope.

## 8.12 QHS – Quality, HSE and Compliance

**SRS requirements: QHS-01 to QHS-06**

Verify:

- Quality records.
- Sample collection.
- Density and temperature records.
- Quality certificates.
- Adulteration complaints.
- Quality holds.
- Licences and permits.
- Calibration and inspection.
- HSE incidents.
- Near-miss reporting.
- Root-cause analysis.
- Corrective actions.
- Permit-to-work records.
- Environmental records.
- Regulatory mapping.

Special attention:

- Licence and permit expiry alerts.
- Calibration validity.
- Quality holds and release permissions.
- Incident audit trails.
- Corrective-action closure.
- Jurisdiction-specific configurable compliance requirements.

Do not treat a numerical loss threshold mentioned in an implementation report as a universal statutory or operational rule. Verify thresholds with the authorised domain and compliance owners.

## 8.13 TRC – Traceability and Recall

**SRS requirements: TRC-01 to TRC-04**

Verify:

- Batch genealogy.
- Forward trace.
- Backward trace.
- Hold propagation.
- Recall propagation.
- Downstream stock identification.
- Blend proportions.
- Blend confidence.

The traceability chain must support:

Crude cargo → Refinery run → Product batch → Terminal tank → Tanker compartment → Station tank → Sales.

Special attention:

- Trace queries must work through both UI and API.
- A quality hold must identify affected downstream stock.
- Recall notifications must reach affected parties.
- Blended batches must preserve relevant source-batch information.

## 8.14 ANL – Analytics and AI

**SRS requirements: ANL-01 to ANL-08**

Verify:

- Network control tower.
- Loss analytics.
- Anomaly detection.
- Demand forecasting.
- Replenishment suggestions.
- Route and load optimisation.
- Margin analytics.
- Dealer scorecards.
- Natural-language queries.
- Report builder.
- Data exports.
- BI API access.

Special attention:

- All analytics must respect tenant and role permissions.
- Forecasts must be evaluated against actual historical results.
- Anomaly detection must not silently modify operational or financial records.
- Natural-language queries must use an authorised query scope.
- Exports must not expose restricted data.
- AI outputs are advisory only.

## 8.15 PLT – Platform Services

**SRS requirements: PLT-01 to PLT-10**

Verify:

- Workflow and approvals.
- Notifications.
- Document management.
- Integration management.
- Units of measurement.
- Localisation.
- Master data.
- Audit logs.
- Feature configuration.
- Tenant-level feature controls.

Special attention:

- Configurable states and transitions.
- Configurable approvers and thresholds.
- Escalations and SLAs.
- Document versioning and expiry.
- Replayable integration events.
- Retry and dead-letter handling.
- Immutable audit records.
- Per-tenant feature configuration.
- Consistent API error formats.

---

# 9. ADDITIONAL PRODUCT-OWNER REQUIREMENTS

The following product direction must be considered alongside the SRS.

Where the SRS does not explicitly define the detail, record it as a product decision or open requirement rather than silently treating it as an existing SRS requirement.

## 9.1 OMC organisational structure

The product is intended to support an OMC with multiple operational zones and a large outlet network.

The proposed configurable geographical structure is:

- North Zone
- South Zone
- East Zone
- West Zone

The system must support configurable geographical and organisational levels instead of hard-coding four zones.

A proposed management structure is:

OMC Administration
→ Central Administration
→ Zonal Management
→ State / Regional Management
→ Territory Management
→ Distributor / Dealer Network
→ Retail Outlet
→ Station Operations

This structure must be mapped to the SRS hierarchy and role templates before implementation.

## 9.2 Distinguish platform administration from OMC administration

Do not combine these responsibilities.

### Platform Super Admin

Responsible for SaaS-level administration:

- Tenant provisioning.
- Platform configuration.
- Feature flags.
- Subscription and plan configuration.
- Platform users.
- Platform support.
- Platform audit.

### OMC Enterprise Administration

Responsible for the petroleum company's business operations:

- Enterprise configuration.
- Business units.
- Regions and zones.
- Pricing.
- Allocation.
- Network.
- Finance.
- Compliance.
- Business reporting.

Platform-level access must not automatically grant unrestricted access to tenant business data.

## 9.3 C1 and C2 outlet operating models

The product owner wants support for two commercial outlet models.

### C1 – Dealer-owned infrastructure

Proposed characteristics:

- Dealer owns or invests in the land and infrastructure.
- Dealer operates the outlet.
- OMC supplies fuel according to the applicable commercial agreement.
- Dealer manages station employees and day-to-day operations.
- OMC has contractually authorised visibility and oversight.

### C2 – Company-provided infrastructure

Proposed characteristics:

- OMC provides or controls the infrastructure.
- OMC supplies fuel.
- An appointed dealer or operator manages the outlet.
- The operator performs daily station operations under the applicable agreement.
- OMC retains the rights and responsibilities defined by the agreement.

### Required implementation direction

The system should support a configurable outlet operating model.

Potential data fields include:

- Outlet operating model.
- Land ownership.
- Infrastructure ownership.
- Asset ownership.
- Fuel inventory ownership.
- Operating party.
- Appointed operator.
- Contract start and end dates.
- Maintenance responsibility.
- Utility responsibility.
- Insurance responsibility.
- Commercial settlement terms.
- Asset handback requirements.
- Termination status.

**Do not invent the legal or financial terms of C1 and C2.**

The product owner and legal/business stakeholders must approve the actual responsibilities, revenue-sharing terms, inventory title, loss liability, maintenance obligations and termination rules.

## 9.4 Allied outlet services

The platform should be designed to accommodate services available at modern fuel stations.

Potential services include:

- Convenience stores.
- Restaurants.
- Food courts.
- Cafes.
- EV charging.
- Battery swapping.
- CNG services.
- Car washing.
- Vehicle servicing.
- Parking.
- Children's play areas.
- Other approved customer amenities.

These should be considered configurable outlet services rather than hard-coded assumptions that every station provides every service.

Potential service information:

- Service category.
- Outlet location.
- Operating status.
- Service operator.
- Ownership model.
- Contract details.
- Opening hours.
- Service availability.
- Pricing configuration.
- Revenue records.
- Maintenance records.
- Compliance documents.

The ownership and operation model may be:

- OMC-owned and OMC-operated.
- Dealer-owned and dealer-operated.
- Dealer-owned and third-party-operated.
- OMC-owned and third-party-operated.

The product owner must approve which models are required for the first release.

Do not create payment, POS, restaurant ordering, booking or third-party revenue-sharing workflows without approved scope.

---

# 10. CROSS-CUTTING IMPLEMENTATION REQUIREMENTS

These areas must be reviewed across all modules.

## 10.1 Role-based access control

Create a complete role-permission matrix.

Permissions should distinguish:

- View.
- Create.
- Edit.
- Submit.
- Approve.
- Reject.
- Verify.
- Close.
- Cancel.
- Reverse.
- Export.
- Configure.
- Administer.

Permissions must also consider:

- Tenant.
- Enterprise.
- Business unit.
- Zone.
- Region.
- Territory.
- Node.
- Asset.
- Product.
- Amount threshold.
- Contractual partner scope.

Frontend hiding is not sufficient. The backend must enforce permissions.

## 10.2 Tenant isolation

Verify:

- Every business record belongs to the correct tenant or authorised shared scope.
- API queries cannot cross tenant boundaries.
- Database row-level security is correctly configured.
- Transaction-local tenant context is established safely.
- Background jobs carry the correct tenant context.
- Exports and analytics preserve tenant restrictions.
- Partner visibility follows active contractual relationships.
- Support access is time-limited, logged and authorised.

Test cross-tenant access explicitly.

## 10.3 Authentication and identity

Verify:

- Secure login.
- Password hashing.
- Access-token expiry.
- Refresh-token rotation.
- Session revocation.
- Password reset.
- Account lockout or throttling.
- MFA for privileged and financial roles.
- Enterprise SSO.
- User activation and deactivation.
- Role changes.
- Audit of privileged actions.

## 10.4 Integration architecture

Maintain a formal integration register.

Potential integration categories include:

| Integration | Purpose | Status |
|---|---|---|
| ERP | Financial and enterprise reconciliation | Provider and scope TBD |
| Banks | Bank statements and financial reconciliation | TBD |
| Payment gateway | Payment collection | Optional / approval required |
| ATG | Automatic tank gauge data | Optional |
| Dispensers | Meter and totalizer data | Optional |
| POS | Non-fuel sales | Scope TBD |
| Weighbridge | Loading and receipt weights | Scope TBD |
| GPS / Telematics | Vehicle tracking | Scope TBD |
| Refinery systems | Production and quality data | Integration boundary required |
| LIMS | Laboratory results | Scope TBD |
| DCS / SCADA | Operational data exchange | Read/reconcile only; no control |
| SSO | Enterprise identity | Provider TBD |
| Messaging | Notifications | Provider TBD |
| Government / tax systems | Statutory data exchange | Jurisdiction and scope TBD |

For every integration, document:

- Business owner.
- Technical owner.
- Data direction.
- API or protocol.
- Authentication.
- Data mapping.
- Retry behaviour.
- Idempotency.
- Failure handling.
- Reconciliation.
- Audit logging.
- Provider dependency.
- Approval status.

## 10.5 Offline and synchronisation

The SRS requires offline-tolerant operation for stations, terminals and drivers.

Verify:

- Local capture.
- Secure local storage.
- Sync queue.
- Retry handling.
- Duplicate prevention.
- Conflict detection.
- Server-authoritative resolution.
- Sync status visibility.
- Audit trail.
- Recovery after prolonged disconnection.

Do not silently overwrite server records with offline changes.

## 10.6 Quantity and financial integrity

All critical quantity and financial calculations must be reviewed.

Use appropriate decimal precision for:

- Fuel quantities.
- Density.
- Temperature.
- Money.
- Tax.
- Margins.
- Yield.
- Loss and gain.
- Blend percentages.

Do not use binary floating-point arithmetic for financial calculations.

Verify:

- Unit conversion.
- Standardised quantity.
- Custody-transfer records.
- Stock movement calculations.
- Financial journal balancing.
- Invoice and payment linkage.
- Reversal and adjustment behaviour.
- Reconciliation tolerances.

## 10.7 API standards

Verify that APIs are:

- Versioned.
- Authenticated.
- Permission-checked.
- Tenant-scoped.
- Paginated where appropriate.
- Filterable.
- Idempotent for create operations where required.
- Consistent in error response format.
- Documented.
- Tested.
- Auditable.

## 10.8 Observability and reliability

Verify:

- Centralised application logs.
- Error monitoring.
- Metrics.
- Distributed traces where appropriate.
- Integration health.
- Workflow failure alerts.
- Database monitoring.
- Background-job monitoring.
- Backup status.
- Operational dashboards.

## 10.9 Backup and disaster recovery

The SRS requires tested database backup and restoration, point-in-time recovery and a disaster-recovery plan before production.

Define and obtain approval for:

- Backup frequency.
- Retention period.
- Restore testing.
- Recovery Point Objective (RPO).
- Recovery Time Objective (RTO).
- Disaster-recovery ownership.
- Recovery validation.

Numeric targets are not defined by the SRS and must be approved.

---

# 11. RECOMMENDED IMPLEMENTATION ORDER

After the repository audit, prioritise work according to dependencies and business risk.

This is an execution recommendation, not a replacement for the SRS delivery phases.

## Sprint 0 – Baseline and traceability

- Verify branch and commit.
- Verify database revision.
- Verify migrations.
- Run existing tests.
- Run frontend build.
- Audit all 129 requirements.
- Create the traceability matrix.
- Create the gap register.
- Resolve baseline discrepancies.

**Exit condition:** A verified implementation baseline exists.

## Sprint 1 – Security and organisational foundation

- Complete RBAC matrix.
- Verify tenant isolation.
- Verify hierarchy.
- Verify partner relationships.
- Verify identity and authentication.
- Verify audit coverage.
- Verify workflow and approval foundations.

**Exit condition:** All business modules have reliable identity, permission and organisational boundaries.

## Sprint 2 – Terminal and logistics

- Complete TRM.
- Complete LOG.
- Verify custody-transfer events.
- Verify loading and delivery.
- Verify seals.
- Verify quantity reconciliation.
- Verify transit-loss workflows.
- Verify delivery evidence.

**Exit condition:** Product movement from terminal to destination is traceable and reconcilable.

## Sprint 3 – Retail and distribution

- Complete RET.
- Complete NET.
- Complete IND.
- Complete PRC.
- Complete station and distributor workflows.
- Verify stock, pricing, credit and allocation.
- Verify station receipt and shift reconciliation.

**Exit condition:** Distributor-to-station operations are functionally complete and auditable.

## Sprint 4 – Customer and commercial ecosystem

- Complete CUS.
- Complete customer-facing workflows.
- Verify fleet and industrial customer permissions.
- Verify cards and dispense authorisation.
- Verify statements and invoices.
- Implement only approved integrations.

**Exit condition:** Approved customer workflows operate securely.

## Sprint 5 – Refinery, trade and traceability

- Complete CRD.
- Complete REF.
- Complete TRD.
- Complete QHS.
- Complete TRC.
- Verify batch genealogy.
- Verify quality holds.
- Verify mass balance.
- Verify forward and backward trace.

**Exit condition:** Upstream and downstream petroleum movements are traceable.

## Sprint 6 – OMC-specific operating models and allied services

- Implement approved OMC hierarchy configuration.
- Implement approved C1/C2 operating-model fields and workflows.
- Implement approved outlet-service configuration.
- Implement approved ownership and operator relationships.
- Verify reporting and permissions across the hierarchy.

**Exit condition:** The approved OMC operating model is represented without breaking existing SRS workflows.

## Sprint 7 – Analytics and production hardening

- Complete ANL.
- Verify forecasts and anomaly detection.
- Verify report builder.
- Verify export permissions.
- Complete performance testing.
- Complete security testing.
- Complete backup restoration testing.
- Complete UAT.
- Complete operational readiness review.

**Exit condition:** All production release criteria are evidenced and approved.

---

# 12. MANDATORY DEVELOPMENT RULES FOR AGENTS

## Before changing code

1. Read the relevant SRS requirement.
2. Identify the requirement ID.
3. Inspect the existing implementation.
4. Identify all dependent modules.
5. Inspect database and migration dependencies.
6. Identify existing tests.
7. Document the exact gap.
8. Propose the smallest safe implementation.

## During implementation

1. Reuse existing architecture and shared components.
2. Do not create duplicate business logic.
3. Do not duplicate APIs without a clear reason.
4. Do not rewrite working modules unnecessarily.
5. Do not modify applied migrations.
6. Do not bypass tenant isolation.
7. Do not bypass backend permission checks.
8. Do not remove audit history.
9. Do not silently delete critical records.
10. Do not edit finalized financial or operational records directly.
11. Use reversal, cancellation or adjustment workflows where required.
12. Use precise decimal types for quantity and financial calculations.
13. Use transactions for critical multi-step operations.
14. Use idempotency for operations that may be retried.
15. Do not hard-code tax, pricing, hierarchy or statutory rules.
16. Keep external integrations configurable.
17. Preserve existing UI and navigation behaviour unless a requirement demands a change.
18. Avoid unrelated refactoring.

## After implementation

1. Run relevant unit tests.
2. Run integration tests.
3. Run permission tests.
4. Run tenant-isolation tests.
5. Run negative tests.
6. Run migration checks.
7. Run backend tests.
8. Run frontend build.
9. Verify API behaviour.
10. Verify UI behaviour.
11. Update requirement traceability.
12. Update the gap register.
13. Document limitations.
14. Report exact test results.

Never report a task as completed based only on code generation or a successful build.

---

# 13. REQUIRED TESTING APPROACH

Testing must cover more than successful user journeys.

## 13.1 Functional testing

Test:

- Valid inputs.
- Invalid inputs.
- Missing mandatory fields.
- Duplicate submissions.
- Invalid workflow transitions.
- Approval and rejection.
- Cancellation.
- Reversal.
- Boundary values.
- Date and time conditions.
- Unit conversions.
- Quantity calculations.
- Financial calculations.

## 13.2 Permission testing

For every important API, test:

- Correct role.
- Incorrect role.
- Unauthenticated user.
- Deactivated user.
- Wrong tenant.
- Wrong organisational scope.
- Expired session.
- Revoked session.
- Restricted support user.
- Privileged action without required approval.

## 13.3 Workflow testing

Test complete end-to-end journeys.

Examples:

### Indent to settlement

Indent → Validation → Credit check → Allocation → Approval → Loading → Dispatch → Receipt → Invoice → Payment → Settlement.

### Station shift

Assigned shift → Opening readings → Shift activity → Closing readings → Submission → Verification → Reconciliation → Closure.

### Cargo receipt

Cargo record → Documentation → Tracking → Arrival → Receipt measurement → Quality verification → Custody transfer → Reconciliation.

### Quality hold and recall

Quality issue → Hold → Affected batch identification → Downstream trace → Notification → Corrective action → Release or recall.

## 13.4 Data-integrity testing

Verify:

- Stock cannot become inconsistent through concurrent updates.
- Duplicate events do not create duplicate movements.
- Financial journals balance.
- Finalized records remain immutable.
- Reversals preserve original history.
- Quantity and unit conversions are consistent.
- Batch genealogy remains complete.
- Tenant boundaries remain enforced.

## 13.5 Non-functional testing

Verify:

- Expected concurrent users.
- Operational response times.
- Database performance.
- Heavy-report performance.
- Background-job behaviour.
- Offline synchronisation.
- Recovery after service interruption.
- Backup restoration.
- Integration failure handling.

The SRS does not define numeric performance, RTO or RPO targets. These must be approved before final performance acceptance.

---

# 14. DEFINITION OF DONE

A feature is complete only when all applicable conditions below are satisfied.

- [ ] Mapped to an exact SRS requirement ID or approved product decision.
- [ ] Existing implementation inspected before modification.
- [ ] Database schema and migration are correct.
- [ ] Backend business logic is complete.
- [ ] API contract is documented.
- [ ] Authentication is enforced.
- [ ] Role permissions are enforced.
- [ ] Tenant and organisational scope are enforced.
- [ ] Audit history is maintained.
- [ ] Workflow transitions are validated.
- [ ] Frontend workflow is functional.
- [ ] Error and empty states are handled.
- [ ] Unit tests pass.
- [ ] Integration tests pass.
- [ ] Negative tests pass.
- [ ] Cross-tenant tests pass where applicable.
- [ ] Financial and quantity integrity is verified where applicable.
- [ ] Existing functionality remains unaffected.
- [ ] Frontend production build passes.
- [ ] Documentation is updated.
- [ ] Traceability matrix is updated.
- [ ] Evidence is recorded.
- [ ] Business acceptance is obtained where required.

---

# 15. DECISIONS THAT AGENTS MUST NOT INVENT

The following decisions require product-owner or authorised stakeholder approval when not already defined in the SRS.

| Decision | Required confirmation |
|---|---|
| Initial geography | Countries, states and tax jurisdictions |
| Anchor customer | OMC, refiner, distributor or another enterprise type |
| OMC hierarchy | Actual organisational structure and zone configuration |
| C1/C2 | Legal, commercial, ownership and operational responsibilities |
| Outlet services | Which allied services are in the first release |
| Service ownership | OMC, dealer or third-party ownership and operation |
| Revenue sharing | Commercial settlement and revenue-sharing terms |
| Tax | Jurisdiction-specific statutory rules |
| Statutory documents | Whether BunkOS issues them or integrates with another system |
| Payments | Whether payment processing is in scope |
| Integrations | Which external systems are required for the pilot |
| Hosting | Hosting provider and data residency |
| SSO | Identity provider and authentication policy |
| Offline | Detailed conflict-resolution rules |
| Performance | Numeric response-time and concurrency targets |
| Availability | Approved uptime, RTO and RPO |
| Pilot | Pilot organisation, geography, modules and success criteria |
| Go-live | Authorised business and technical sign-off |

Record every unresolved decision in the gap register or a dedicated decision log.

---

# 16. REQUIRED AGENT TASK REPORT FORMAT

After every implementation task, Amazon Q or Antigravity must provide the following report.

## Task Report

**Task ID:**  
**Task Name:**  
**Status:** IMPLEMENTED / PARTIAL / BLOCKED  
**Related SRS IDs:**  
**Related Business Rules:**  
**Related Acceptance Criteria:**  

### 1. Existing implementation
Describe what existed before the changes.

### 2. Identified gap
Explain the exact missing or incorrect behaviour.

### 3. Implementation performed
Describe the changes made.

### 4. Files changed
List every modified or created file.

### 5. Database changes
Describe migrations, schema changes and constraints.

### 6. API changes
List endpoints, request schemas, response schemas and permissions.

### 7. Frontend changes
List pages, components and user workflows.

### 8. Security
Explain authentication, authorisation, tenant isolation and audit behaviour.

### 9. Testing
Report exact commands and results.

### 10. Limitations
List anything incomplete, blocked or not verified.

### 11. Regression impact
Explain which existing modules or workflows were tested.

### 12. Next recommended task
Identify the next dependency or implementation step.

Do not use vague statements such as "completed successfully" without evidence.

---

# 17. FIRST EXECUTION PROMPT FOR AMAZON Q AND ANTIGRAVITY

Copy and provide the following prompt to the coding agents.

---

You are working on the existing BunkOS Petroleum Value Chain Platform repository.

Read the following project documents first:

1. `BunkOS_SRS_v2.1.md`
2. `BunkOS_Product_Requirements_Document.docx`
3. `BUNKOS_REMAINING_IMPLEMENTATION_ROADMAP.md`

The SRS v2.1 is the authoritative functional requirements baseline.

The implementation report claims that Phases 0–6 have been implemented and that 104/104 automated tests pass. These claims must be verified against the actual repository.

## YOUR FIRST TASK: COMPLETE IMPLEMENTATION AUDIT

Do not modify application code during this first task.

### Step 1 – Repository inspection

Inspect:

- Git branch.
- Current commit.
- Working-tree status.
- Repository structure.
- Backend architecture.
- Frontend architecture.
- Database configuration.
- Alembic migration history.
- Existing API routes.
- Existing frontend routes.
- Existing automated tests.
- Existing project documentation.

### Step 2 – Verify the reported baseline

Verify the reported technology stack and implementation claims.

Run the existing backend test suite and frontend production build.

Inspect the current database migration revision.

Identify discrepancies between the report and actual repository.

### Step 3 – Complete requirement-level audit

Audit all:

- 129 functional requirements.
- 24 business rules.
- 15 acceptance criteria.
- 32 role templates.
- 5 logical planes.
- 9 organisational layers.
- 15 functional modules.

For each requirement, inspect the database, backend, API, security, frontend and test implementation.

Assign one of these statuses:

- IMPLEMENTED
- PARTIAL
- MISSING
- NOT VERIFIED
- BLOCKED
- NOT IN SCOPE

Do not mark a requirement as implemented simply because a route, table or component exists.

### Step 4 – Resolve discrepancies

Investigate:

- SRS versus implementation-report phase numbering.
- Alembic migration history.
- Analytics endpoint count.
- Requirement coverage.
- Authentication and refresh-token behaviour.
- Tenant isolation.
- Role and permission enforcement.
- Missing security and production-readiness evidence.

### Step 5 – Create the audit documentation

Create:

1. `docs/REQUIREMENT_TRACEABILITY_MATRIX.md`
2. `docs/IMPLEMENTATION_GAP_REGISTER.md`
3. `docs/BASELINE_VERIFICATION_REPORT.md`
4. `docs/AGENT_EXECUTION_PLAN.md`

Include exact evidence and file references wherever possible.

### Step 6 – Prepare implementation priorities

Rank gaps based on:

- Security risk.
- Data-integrity risk.
- Business impact.
- SRS priority and dependencies.
- Pilot readiness.
- Technical dependencies.

Identify the smallest safe implementation increments.

### STRICT RULES

- Do not rebuild the application.
- Do not change the technology stack.
- Do not modify working functionality.
- Do not change applied database migrations.
- Do not create duplicate modules.
- Do not bypass tenant isolation or permissions.
- Do not invent business rules.
- Do not mark unverified requirements as complete.
- Do not implement optional integrations without approval.
- Do not change existing workflows during the audit.

**Stop after producing the four audit documents.**

Present the findings, implementation gaps and recommended execution order for review before beginning the next development phase.

---

# 18. CURRENT OVERALL PROJECT POSITION

Based on the implementation report, BunkOS has a substantial reported foundation across platform, retail, distribution, commercial operations, logistics, refinery, trade and intelligence.

However, the report alone does not prove that every SRS requirement is fully implemented.

The immediate priority is not to rewrite or rebuild the system.

The immediate priority is to:

1. Verify the existing implementation.
2. Establish requirement-level traceability.
3. Identify genuine missing and partial functionality.
4. Resolve security and architecture gaps.
5. Prioritise the remaining work.
6. Implement only verified gaps.
7. Test complete end-to-end business workflows.
8. Establish UAT and production readiness.

**Next milestone: Complete the repository audit and produce an evidence-backed implementation gap register.**

Only after that milestone should the agents begin the next implementation cycle.

---

# 19. SOURCE AND EVIDENCE BOUNDARIES

This roadmap uses:

- BunkOS SRS v2.1 as the primary requirements baseline.
- BunkOS Product Requirements Document v1.0 as the product interpretation.
- The implementation report dated 27 November 2026 as the reported implementation baseline.
- Product-owner direction for the proposed OMC structure, C1/C2 operating models and allied outlet services.

The following distinctions must remain clear:

1. **SRS requirement:** A requirement explicitly defined in SRS v2.1.
2. **PRD interpretation:** A product-level explanation derived from the SRS.
3. **Reported implementation:** A feature or result claimed by the implementation report.
4. **Verified implementation:** A feature confirmed through repository inspection and testing.
5. **Product-owner direction:** Additional product expectations that may need formal requirements.
6. **Open decision:** A detail that must be approved before implementation.

Never convert a reported implementation claim into a verified completion status without evidence.

Never convert a proposed product feature into an approved mandatory SRS requirement without authorisation.

**End of BunkOS Remaining Implementation Roadmap.**