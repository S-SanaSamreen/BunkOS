# BunkOS — Requirement Traceability Matrix
**Date:** 2026-12-01 | **Auditor:** Amazon Q | **SRS Baseline:** v2.1

Status values: IMPLEMENTED | PARTIAL | MISSING | NOT_VERIFIED | BLOCKED | NOT_IN_SCOPE

---

## Module RET — Retail Station Operations (Phase 1)

| ID | Capability | DB | Backend | API | Frontend | Tests | Status |
|---|---|---|---|---|---|---|---|
| RET-01 | Station config: dispensers, nozzles, tanks | 0008_station_assets | station/models.py | POST/GET /stations/{id}/dispensers,nozzles,tanks | /station | test_station_phase1.py | IMPLEMENTED |
| RET-02 | Shift lifecycle (8 states) | 0009_shifts_and_readings | station/services.py | POST /shifts, PATCH close/verify | /station | test_station_phase1.py | IMPLEMENTED |
| RET-03 | Meter readings (nozzle-level open/close) | 0009_shifts_and_readings | station/services.py | POST /shifts/{id}/readings | /station | test_station_phase1.py | IMPLEMENTED |
| RET-04 | Reading validation (block close < open) | 0009_shifts_and_readings | station/services.py | enforced in service layer | /station | test_station_phase1.py | IMPLEMENTED |
| RET-05 | Corrections with audit history | 0009_shifts_and_readings | station/services.py | POST /shifts/{id}/readings/{id}/corrections | /station | test_station_phase1.py | IMPLEMENTED |
| RET-06 | Sales reconciliation + variance | 0009_shifts_and_readings | station/services.py | shift close calculates variance | /station | test_station_phase1.py | IMPLEMENTED |
| RET-07 | Fuel inventory from movements | 0005_ledgers_and_custody | ledgers/services.py | ledger entries on receipt/dispense | /station | test_ledgers_immutability.py | IMPLEMENTED |
| RET-08 | Fuel receipts (ordered/delivered/received) | 0010_fuel_receipts | station/services.py | POST/GET /stations/{id}/receipts | /station | test_station_phase1.py | IMPLEMENTED |
| RET-09 | Station credit (limits, aging, statements) | 0011_station_credit | station/services.py | POST/GET /stations/{id}/credit-customers | /station | test_station_phase1.py | IMPLEMENTED |
| RET-10 | Compliance documents with expiry alerts | 0012_compliance_and_maintenance | station/services.py | POST/GET /stations/{id}/compliance | /station | test_station_phase1.py | IMPLEMENTED |
| RET-11 | Maintenance workflow | 0012_compliance_and_maintenance | station/services.py | POST/GET /stations/{id}/maintenance | /station | test_station_phase1.py | IMPLEMENTED |
| RET-12 | Station audit | 0013_station_audit | station/services.py | POST/GET /stations/{id}/audits | /station | test_station_phase1.py | IMPLEMENTED |
| RET-13 | Linked receipts (indent→trip→loading→seals) | 0016_supply_logistics | log/models.py | trip/receipt linkage partial | /station | none | PARTIAL |
| RET-14 | Wet-stock management (dip vs book daily) | none | none | none | none | none | MISSING |
| RET-15 | Device integration (ATG/dispenser) | none | none | none | none | none | NOT_IN_SCOPE |
| RET-16 | Price sync from enterprise notices | 0014_distribution_network | prc/services.py | price build-up exists; push to station partial | /station | none | PARTIAL |
| RET-17 | Non-fuel / new energy products | 0004_master_data_and_uom | master_data/models.py | product master configurable | none | none | PARTIAL |
| RET-18 | Calibration certificates with expiry | none | none | none | none | none | MISSING |
| RET-19 | Offline mode + sync | none | none | none | none | none | MISSING |
| RET-20 | Station KPIs (throughput, loss trend) | none | anl/services.py partial | /analytics/scorecards partial | /intelligence | test_intelligence_phase6.py | PARTIAL |

---

## Module CRD — Crude Sourcing & Cargo Management (Phase 5)

| ID | Capability | DB | Backend | API | Frontend | Tests | Status |
|---|---|---|---|---|---|---|---|
| CRD-01 | Crude catalogue (grades, assay) | 0017_refinery_trade | ref/models.py CrudeCargo | GET /refinery/cargoes | /refinery | test_refinery_trade_phase5.py | PARTIAL |
| CRD-02 | Contracts (term/spot, Incoterms) | none | none | none | none | none | MISSING |
| CRD-03 | Cargo record (vessel, voyage, BL qty) | 0017_refinery_trade | ref/models.py CrudeCargo | POST /refinery/cargoes | /refinery | test_refinery_trade_phase5.py | IMPLEMENTED |
| CRD-04 | Cargo documents (BL, CoO, certs) | none | none | none | none | none | MISSING |
| CRD-05 | Cargo tracking (nominated→closed) | 0017_refinery_trade | ref/models.py CargoStatus | PATCH /refinery/cargoes/{id}/status | /refinery | test_refinery_trade_phase5.py | IMPLEMENTED |
| CRD-06 | Receipt (shore qty vs BL, loss/gain) | 0017_refinery_trade | ref/services.py shore_received_mt | PATCH status with shore_received_mt | /refinery | test_refinery_trade_phase5.py | PARTIAL |
| CRD-07 | Domestic crude (pipeline/rail custody) | none | none | none | none | none | MISSING |

---

## Module REF — Refinery Operations (Phase 5)

| ID | Capability | DB | Backend | API | Frontend | Tests | Status |
|---|---|---|---|---|---|---|---|
| REF-01 | Crude receipt and tankage | none | none | none | none | none | MISSING |
| REF-02 | Processing runs | 0017_refinery_trade | ref/models.py RefineryRun | POST/GET /refinery/runs | /refinery | test_refinery_trade_phase5.py | IMPLEMENTED |
| REF-03 | Product yield by stream | 0017_refinery_trade | ref/services.py complete_run yields | POST /refinery/runs/{id}/complete | /refinery | test_refinery_trade_phase5.py | IMPLEMENTED |
| REF-04 | Blending (recipes, ethanol ratios) | 0017b_fix_blend_pct | ref/models.py blend_proportion_pct | genealogy links carry blend_pct | /refinery | test_refinery_trade_phase5.py | PARTIAL |
| REF-05 | Mass balance (crude in vs products out) | 0017_refinery_trade | ref/services.py mass_balance_variance | run complete calculates variance | /refinery | test_refinery_trade_phase5.py | PARTIAL |
| REF-06 | Lab and quality (samples, CoA) | 0017_refinery_trade | ref/models.py QualityStatus | PATCH /refinery/batches/{id}/quality | /refinery | test_refinery_trade_phase5.py | PARTIAL |
| REF-07 | Planning and scheduling | none | none | none | none | none | MISSING |
| REF-08 | Turnaround / shutdown calendar | none | none | none | none | none | MISSING |
| REF-09 | Product release (quality gate) | 0017_refinery_trade | ref/services.py quality_status=APPROVED | PATCH quality blocks allocation | /refinery | test_refinery_trade_phase5.py | IMPLEMENTED |
| REF-10 | Integration (DCS/SCADA/LIMS) | none | none | none | none | none | NOT_IN_SCOPE |

---

## Module TRD — Trade: Import, Export & Customs (Phase 5)

| ID | Capability | DB | Backend | API | Frontend | Tests | Status |
|---|---|---|---|---|---|---|---|
| TRD-01 | Trade deals (counterparty, qty, price) | 0017_refinery_trade | ref/models.py TradeDeal | POST/GET /refinery/deals | /refinery | test_refinery_trade_phase5.py | IMPLEMENTED |
| TRD-02 | Shipments (vessel, berth, demurrage) | none | none | none | none | none | MISSING |
| TRD-03 | Customs documentation | 0017_refinery_trade | ref/models.py CustomsEntry | POST/GET /refinery/customs | /refinery | test_refinery_trade_phase5.py | PARTIAL |
| TRD-04 | Trade finance (LC, bank guarantees) | none | none | none | none | none | MISSING |
| TRD-05 | Inspection (surveyor, qty/quality certs) | none | none | none | none | none | MISSING |
| TRD-06 | Multi-currency (FX, exposure) | none | none | none | none | none | MISSING |
| TRD-07 | Regulatory controls (licence, screening) | none | none | none | none | none | MISSING |
| TRD-08 | Claims (qty, quality, demurrage) | none | none | none | none | none | MISSING |

---

## Module TRM — Terminal, Depot & Pipeline Operations (Phase 3)

| ID | Capability | DB | Backend | API | Frontend | Tests | Status |
|---|---|---|---|---|---|---|---|
| TRM-01 | Tank farm (master, gauge, strapping) | none | none | none | none | none | MISSING |
| TRM-02 | Receipts (pipeline/ship/rail/road) | none | none | none | none | none | MISSING |
| TRM-03 | Gantry and loading (bay, queue, auth) | 0016_supply_logistics | log/models.py TerminalLoading | POST /logistics/loadings | /logistics | test_logistics_phase4.py | PARTIAL |
| TRM-04 | Weighbridge (gross/tare/net) | none | none | none | none | none | MISSING |
| TRM-05 | Stock ledger (per tank and product) | none | none | none | none | none | MISSING |
| TRM-06 | Loss and gain (evaporation, measurement) | 0016_supply_logistics | log/models.py TransitLossRecord | POST /logistics/trips/{id}/transit-loss | /logistics | test_logistics_phase4.py | PARTIAL |
| TRM-07 | Quality at dispatch (density, temp, seals) | 0016_supply_logistics | log/models.py seal_numbers | loading record has seal_numbers | /logistics | test_logistics_phase4.py | PARTIAL |
| TRM-08 | Pipeline and rail | none | none | none | none | none | MISSING |
| TRM-09 | Safety (permits, checklists, incidents) | none | none | none | none | none | MISSING |

---

## Module LOG — Logistics & Transport (Phase 3)

| ID | Capability | DB | Backend | API | Frontend | Tests | Status |
|---|---|---|---|---|---|---|---|
| LOG-01 | Fleet registry (transporters, trucks, drivers) | none | none | none | none | none | MISSING |
| LOG-02 | Trip planning (from indent, vehicle/driver) | 0016_supply_logistics | log/models.py TankerTrip | POST /logistics/trips | /logistics | test_logistics_phase4.py | PARTIAL |
| LOG-03 | Tracking (GPS, geofences, deviation) | none | none | none | none | none | NOT_IN_SCOPE |
| LOG-04 | Seals and tamper control | 0016_supply_logistics | log/models.py seal_numbers | loading + receipt seal fields | /logistics | test_logistics_phase4.py | PARTIAL |
| LOG-05 | Delivery proof (dips, acknowledgment) | 0016_supply_logistics | log/models.py CustodyTransfer | POST /logistics/trips/{id}/custody | /logistics | test_logistics_phase4.py | PARTIAL |
| LOG-06 | Transit loss (temp-corrected variance) | 0016_supply_logistics | log/models.py TransitLossRecord | POST /logistics/trips/{id}/transit-loss | /logistics | test_logistics_phase4.py | IMPLEMENTED |
| LOG-07 | Freight (rates, transporter invoice) | none | none | none | none | none | MISSING |
| LOG-08 | Fleet maintenance (service, tyre, permits) | none | none | none | none | none | MISSING |
| LOG-09 | Statutory transport documents (e-way bill) | none | none | none | none | none | NOT_IN_SCOPE |
| LOG-10 | Alternate modes (coastal, rail, pipeline) | none | none | none | none | none | MISSING |

---

## Module PRC — Pricing & Tax (Phase 2)

| ID | Capability | DB | Backend | API | Frontend | Tests | Status |
|---|---|---|---|---|---|---|---|
| PRC-01 | Price build-up (base, freight, margin, tax) | 0014_distribution_network | prc/models.py PriceBuildUp | POST/GET /pricing/buildups | /network | test_phase2_api_routes.py | IMPLEMENTED |
| PRC-02 | Price revision with effective date + approval | 0014_distribution_network | prc/services.py | POST /pricing/buildups | /network | test_phase2_api_routes.py | PARTIAL |
| PRC-03 | Station selling price history | 0008_station_assets | station/models.py StationPrice | POST /stations/{id}/prices | /station | test_station_phase1.py | IMPLEMENTED |
| PRC-04 | Tax rules (configurable, versioned) | 0014_distribution_network | prc/models.py TaxRule | POST/GET /pricing/tax-rules | /network | test_phase2_api_routes.py | IMPLEMENTED |
| PRC-05 | Dealer margins by product/volume slab | 0014_distribution_network | prc/models.py MarginRule | POST/GET /pricing/margins | /network | test_phase2_api_routes.py | IMPLEMENTED |
| PRC-06 | Schemes (rebates, incentives) | 0014_distribution_network | prc/models.py CommercialScheme | POST/GET /pricing/schemes | /network | test_phase2_api_routes.py | IMPLEMENTED |

---

## Module IND — Indent, Allocation & Order Management (Phase 2)

| ID | Capability | DB | Backend | API | Frontend | Tests | Status |
|---|---|---|---|---|---|---|---|
| IND-01 | Indent creation (dealer/auto-indent) | 0014_distribution_network | ind/models.py Indent | POST /indents | /network | test_distribution_network_phase2.py | IMPLEMENTED |
| IND-02 | Validation (eligibility, ullage, min/max) | 0014_distribution_network | ind/services.py | service-layer validation | /network | test_distribution_network_phase2.py | PARTIAL |
| IND-03 | Allocation (quota, supply-source) | 0014_distribution_network | ind/services.py | PATCH /indents/{id}/allocate | /network | test_distribution_network_phase2.py | IMPLEMENTED |
| IND-04 | Credit and payment check | 0014_distribution_network | ind/services.py credit_check | credit check in allocation flow | /network | test_distribution_network_phase2.py | IMPLEMENTED |
| IND-05 | Approval matrix (configurable thresholds) | 0006_workflow_engine | workflow/services.py | workflow engine exists; indent approval partial | /network | test_workflow_engine.py | PARTIAL |
| IND-06 | Order changes (amend, split, cancel) | 0014_distribution_network | ind/services.py | PATCH /indents/{id}/cancel | /network | test_distribution_network_phase2.py | PARTIAL |
| IND-07 | Dry-out management (projected run-out) | 0014_distribution_network | ind/services.py dry_out_alerts | GET /indents/dry-out-alerts | /network | test_distribution_network_phase2.py | IMPLEMENTED |
| IND-08 | Demand forecasting | 0014_distribution_network | anl/services.py forecast | GET /analytics/forecast/demand | /intelligence | test_intelligence_phase6.py | PARTIAL |

---

## Module NET — Dealer, Distributor & Sub-Dealer Network (Phase 2)

| ID | Capability | DB | Backend | API | Frontend | Tests | Status |
|---|---|---|---|---|---|---|---|
| NET-01 | Onboarding (KYC, docs, approval) | 0002_tenancy_and_partners | net/models.py PartnerAgreement | POST /network/agreements | /network | test_distribution_network_phase2.py | PARTIAL |
| NET-02 | Network structure (configurable tiers) | 0002_tenancy_and_partners | platform/models.py Node hierarchy | tenant hierarchy in DB | /enterprise | test_tenancy_hierarchy.py | IMPLEMENTED |
| NET-03 | Agreements (terms, territory, margin) | 0014_distribution_network | net/models.py PartnerAgreement | POST/GET /network/agreements | /network | test_distribution_network_phase2.py | IMPLEMENTED |
| NET-04 | Credit profile (limit, deposit, guarantees) | 0014_distribution_network | net/models.py CreditProfile, BankGuarantee | POST/GET /network/credit-profiles | /network | test_distribution_network_phase2.py | IMPLEMENTED |
| NET-05 | Performance (volume, payment, audit scores) | none | anl/services.py scorecards | GET /analytics/scorecards | /intelligence | test_intelligence_phase6.py | PARTIAL |
| NET-06 | Territory management | 0014_distribution_network | net/models.py TerritoryOutlet | POST/GET /network/territories | /network | test_distribution_network_phase2.py | IMPLEMENTED |
| NET-07 | Sub-dealer operations (indents, ledger) | 0014_distribution_network | ind/services.py | indent flow covers sub-dealers | /network | test_distribution_network_phase2.py | PARTIAL |
| NET-08 | Offboarding (suspension, settlement) | none | none | none | none | none | MISSING |

---

## Module FIN — Finance, Credit & Settlement (Phase 2)

| ID | Capability | DB | Backend | API | Frontend | Tests | Status |
|---|---|---|---|---|---|---|---|
| FIN-01 | Party ledger (invoices, receipts, notes) | 0014_distribution_network | fin/models.py PartyLedgerEntry | GET /commercial/ledger | /network | test_distribution_network_phase2.py | IMPLEMENTED |
| FIN-02 | Invoicing (from dispatch, tax docs) | 0014_distribution_network | fin/models.py Invoice | POST/GET /commercial/invoices | /network | test_distribution_network_phase2.py | IMPLEMENTED |
| FIN-03 | Payments (multiple methods, auto-match) | 0014_distribution_network | fin/models.py Payment | POST /commercial/payments | /network | test_distribution_network_phase2.py | IMPLEMENTED |
| FIN-04 | Credit management (limit, aging, blocking) | 0014_distribution_network | net/models.py CreditProfile | credit check in indent flow | /network | test_distribution_network_phase2.py | IMPLEMENTED |
| FIN-05 | Guarantees and deposits (expiry, renewal) | 0014_distribution_network | net/models.py BankGuarantee, SecurityDeposit | POST/GET /network/guarantees | /network | test_distribution_network_phase2.py | IMPLEMENTED |
| FIN-06 | Loss and claim settlement (credit/debit notes) | 0016_supply_logistics | log/models.py TransitLossRecord | transit loss creates exception | /logistics | test_logistics_phase4.py | PARTIAL |
| FIN-07 | Intercompany transfers | none | none | none | none | none | MISSING |
| FIN-08 | Reconciliation (bank statement matching) | none | none | none | none | none | MISSING |
| FIN-09 | ERP export | none | none | none | none | none | NOT_IN_SCOPE |

---

## Module CUS — Customer Layer (Phase 4)

| ID | Capability | DB | Backend | API | Frontend | Tests | Status |
|---|---|---|---|---|---|---|---|
| CUS-01 | Fleet customers (vehicles, cards, limits) | 0015_commercial_operations | com/models.py B2BAccount, FleetVehicle, FuelCard | POST/GET /commercial-ops/accounts | /customer | test_commercial_phase3.py | IMPLEMENTED |
| CUS-02 | Industrial and bulk buyers (contracts) | 0015_commercial_operations | com/models.py BulkSupplyContract | POST/GET /commercial-ops/contracts | /customer | test_commercial_phase3.py | PARTIAL |
| CUS-03 | Aviation and marine | none | none | none | none | none | NOT_IN_SCOPE |
| CUS-04 | Institutional buyers (rate contracts) | none | none | none | none | none | MISSING |
| CUS-05 | Retail consumers (mobile app, loyalty) | none | none | none | none | none | NOT_IN_SCOPE |
| CUS-06 | Credit customers (self-service ledger) | 0011_station_credit | station/services.py | GET /stations/{id}/credit-customers | /customer | test_station_phase1.py | PARTIAL |

---

## Module QHS — Quality, Compliance & HSE (Phase 1/3/5)

| ID | Capability | DB | Backend | API | Frontend | Tests | Status |
|---|---|---|---|---|---|---|---|
| QHS-01 | Quality and quantity control (holds, recall) | 0017_refinery_trade | ref/services.py raise_hold | POST /refinery/batches/{id}/hold | /refinery | test_refinery_trade_phase5.py | PARTIAL |
| QHS-02 | Licences and permits with expiry alerts | 0012_compliance_and_maintenance | station/models.py ComplianceItem | GET /stations/{id}/compliance/expiring | /station | test_station_phase1.py | IMPLEMENTED |
| QHS-03 | Calibration and inspection schedules | none | none | none | none | none | MISSING |
| QHS-04 | HSE incidents, near-miss, corrective actions | none | none | none | none | none | MISSING |
| QHS-05 | Environmental records | none | none | none | none | none | MISSING |
| QHS-06 | Regulatory mapping (configurable per jurisdiction) | none | none | none | none | none | MISSING |

---

## Module TRC — Traceability & Recall (Phase 3/5)

| ID | Capability | DB | Backend | API | Frontend | Tests | Status |
|---|---|---|---|---|---|---|---|
| TRC-01 | Batch genealogy (cargo→run→batch→tank→sale) | 0017_refinery_trade | ref/models.py BatchGenealogyLink | POST /refinery/genealogy | /refinery | test_refinery_trade_phase5.py | PARTIAL |
| TRC-02 | Trace queries (forward and backward via UI+API) | 0017_refinery_trade | ref/services.py forward/backward_trace | GET /refinery/genealogy/forward/{id} | /refinery | test_refinery_trade_phase5.py | IMPLEMENTED |
| TRC-03 | Hold and recall (flag downstream, notify) | 0017_refinery_trade | ref/services.py raise_hold | POST /refinery/batches/{id}/hold | /refinery | test_refinery_trade_phase5.py | PARTIAL |
| TRC-04 | Blend confidence (proportions where tanks mix) | 0017b_fix_blend_pct | ref/models.py blend_proportion_pct | genealogy link carries blend_pct | /refinery | test_refinery_trade_phase5.py | PARTIAL |

---

## Module ANL — Analytics & AI (Phase 4/6)

| ID | Capability | DB | Backend | API | Frontend | Tests | Status |
|---|---|---|---|---|---|---|---|
| ANL-01 | Control tower (live map, supply, dry-outs) | none | none | none | none | none | MISSING |
| ANL-02 | Loss analytics (by hop, node, transporter) | reads existing tables | anl/services.py get_loss_summary | GET /analytics/loss | /intelligence | test_intelligence_phase6.py | IMPLEMENTED |
| ANL-03 | Anomaly detection (meter-to-sales mismatch) | reads existing tables | anl/services.py get_meter_anomalies | GET /analytics/anomalies/meter | /intelligence | test_intelligence_phase6.py | IMPLEMENTED |
| ANL-04 | Planning (forecasts, replenishment, route opt) | reads existing tables | anl/services.py get_demand_forecast | GET /analytics/forecast/demand | /intelligence | test_intelligence_phase6.py | PARTIAL |
| ANL-05 | Margin analytics (by product, node, dealer) | reads existing tables | anl/services.py get_margin_analytics | GET /analytics/margins | /intelligence | test_intelligence_phase6.py | IMPLEMENTED |
| ANL-06 | Dealer scorecards | reads existing tables | anl/services.py get_dealer_scorecards | GET /analytics/scorecards | /intelligence | test_intelligence_phase6.py | IMPLEMENTED |
| ANL-07 | Natural-language query | reads existing tables | anl/services.py natural_language_query | POST /analytics/query | /intelligence | test_intelligence_phase6.py | PARTIAL |
| ANL-08 | Report builder (self-service, export, BI API) | reads existing tables | anl/services.py run_report | POST /analytics/reports/run | /intelligence | test_intelligence_phase6.py | IMPLEMENTED |

---

## Module PLT — Platform Services (Phase 0)

| ID | Capability | DB | Backend | API | Frontend | Tests | Status |
|---|---|---|---|---|---|---|---|
| PLT-01 | Workflow and approvals (configurable states) | 0006_workflow_engine | workflow/models.py WorkflowInstance | workflow engine in services | none | test_workflow_engine.py | IMPLEMENTED |
| PLT-02 | Rules engine (tolerances, thresholds) | 0006_workflow_engine | workflow/models.py ApprovalRule | approval rules in workflow | none | test_workflow_engine.py | PARTIAL |
| PLT-03 | Units and conversion (litre, MT, barrel) | 0004_master_data_and_uom | master_data/uom_service.py | UoM conversion service | none | test_uom_conversion.py | IMPLEMENTED |
| PLT-04 | Document management (versioning, expiry) | 0007_audit_and_documents | audit/models.py Document | document service | none | test_audit_and_documents.py | PARTIAL |
| PLT-05 | Notifications (in-app, email, SMS, push) | none | none | none | none | none | MISSING |
| PLT-06 | Integration layer (webhooks, connectors) | none | none | none | none | none | MISSING |
| PLT-07 | Localisation (multi-language, multi-currency) | none | none | none | none | none | MISSING |
| PLT-08 | Master data (product, UoM, location, party) | 0004_master_data_and_uom | master_data/models.py | product/UoM masters | none | test_uom_conversion.py | IMPLEMENTED |
| PLT-09 | Audit log (immutable, all modules) | 0007_audit_and_documents | audit/models.py AuditEvent | audit service | none | test_audit_and_documents.py | IMPLEMENTED |
| PLT-10 | Feature configuration (per-tenant toggles) | none | none | none | none | none | MISSING |

---

## Summary

| Module | Total Reqs | IMPLEMENTED | PARTIAL | MISSING | NOT_IN_SCOPE |
|---|---|---|---|---|---|
| RET | 20 | 12 | 4 | 3 | 1 |
| CRD | 7 | 2 | 2 | 3 | 0 |
| REF | 10 | 3 | 3 | 3 | 1 |
| TRD | 8 | 1 | 1 | 6 | 0 |
| TRM | 9 | 0 | 3 | 5 | 1 |
| LOG | 10 | 1 | 4 | 3 | 2 |
| PRC | 6 | 5 | 1 | 0 | 0 |
| IND | 8 | 4 | 3 | 0 | 1 |
| NET | 8 | 4 | 3 | 1 | 0 |
| FIN | 9 | 5 | 1 | 2 | 1 |
| CUS | 6 | 1 | 2 | 1 | 2 |
| QHS | 6 | 1 | 1 | 4 | 0 |
| TRC | 4 | 1 | 3 | 0 | 0 |
| ANL | 8 | 5 | 2 | 1 | 0 |
| PLT | 10 | 4 | 2 | 4 | 0 |
| **TOTAL** | **129** | **49 (38%)** | **35 (27%)** | **36 (28%)** | **9 (7%)** |
