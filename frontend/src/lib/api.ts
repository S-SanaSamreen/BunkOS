/**
 * BunkOS API client.
 * Centralises token injection and error handling.
 * Never trust tenant IDs or permissions from the browser —
 * they are validated server-side on every request.
 */

const BASE = process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8000/api/v1";

export interface TokenPair {
  access_token: string;
  refresh_token: string;
  token_type: string;
  active_tenant_id: string;
}

export interface UserProfile {
  user_id: string;
  email: string;
  full_name: string;
  active_tenant_id: string;
  permissions: string[];
}

export class ApiError extends Error {
  constructor(
    public status: number,
    public detail: string,
  ) {
    super(detail);
    this.name = "ApiError";
  }
}

async function request<T>(
  path: string,
  options: RequestInit & { token?: string } = {},
): Promise<T> {
  const { token, ...init } = options;
  const headers: Record<string, string> = {
    "Content-Type": "application/json",
    ...(init.headers as Record<string, string>),
  };
  if (token) headers["Authorization"] = `Bearer ${token}`;

  const res = await fetch(`${BASE}${path}`, { ...init, headers });
  if (!res.ok) {
    let detail = res.statusText;
    try {
      const body = await res.json();
      detail = body.detail ?? detail;
    } catch {}
    throw new ApiError(res.status, detail);
  }
  if (res.status === 204) return undefined as T;
  return res.json() as Promise<T>;
}

export const api = {
  login: (email: string, password: string, tenant_id?: string) =>
    request<TokenPair>("/auth/login", {
      method: "POST",
      body: JSON.stringify({ email, password, tenant_id }),
    }),

  refresh: (refresh_token: string) =>
    request<{ access_token: string; refresh_token: string; token_type: string }>(
      "/auth/refresh",
      { method: "POST", body: JSON.stringify({ refresh_token }) },
    ),

  logout: (token: string) =>
    request<void>("/auth/logout", { method: "POST", token }),

  me: (token: string) =>
    request<UserProfile>("/auth/me", { token }),

  switchContext: (token: string, target_tenant_id: string) =>
    request<{ access_token: string; active_tenant_id: string; token_type: string }>(
      "/auth/switch-context",
      { method: "POST", token, body: JSON.stringify({ target_tenant_id }) },
    ),

  // ── Station Assets ───────────────────────────────────────────────

  stationDispensers: {
    list: (token: string, node_id: string) =>
      request<DispenserResponse[]>(`/stations/${node_id}/dispensers`, { token }),
    create: (token: string, node_id: string, body: DispenserCreate) =>
      request<DispenserResponse>(`/stations/${node_id}/dispensers`, {
        method: "POST",
        body: JSON.stringify(body),
        token,
      }),
  },

  stationNozzles: {
    create: (token: string, node_id: string, dispenser_id: string, body: NozzleCreate) =>
      request<NozzleResponse>(`/stations/${node_id}/dispensers/${dispenser_id}/nozzles`, {
        method: "POST",
        body: JSON.stringify(body),
        token,
      }),
  },

  stationTanks: {
    list: (token: string, node_id: string) =>
      request<StorageTankResponse[]>(`/stations/${node_id}/tanks`, { token }),
    create: (token: string, node_id: string, body: StorageTankCreate) =>
      request<StorageTankResponse>(`/stations/${node_id}/tanks`, {
        method: "POST",
        body: JSON.stringify(body),
        token,
      }),
  },

  stationPrices: {
    create: (token: string, node_id: string, body: StationPriceCreate) =>
      request<StationPriceResponse>(`/stations/${node_id}/prices`, {
        method: "POST",
        body: JSON.stringify(body),
        token,
      }),
  },

  // ── Shifts ───────────────────────────────────────────────────────

  stationShifts: {
    list: (token: string, node_id: string) =>
      request<ShiftResponse[]>(`/stations/${node_id}/shifts`, { token }),
    open: (token: string, node_id: string, body: ShiftCreate) =>
      request<ShiftResponse>(`/stations/${node_id}/shifts`, {
        method: "POST",
        body: JSON.stringify(body),
        token,
      }),
    recordReading: (token: string, node_id: string, shift_id: string, body: MeterReadingCreate) =>
      request<MeterReadingResponse>(`/stations/${node_id}/shifts/${shift_id}/readings`, {
        method: "POST",
        body: JSON.stringify(body),
        token,
      }),
    correctReading: (token: string, node_id: string, shift_id: string, reading_id: string, body: ReadingCorrectionCreate) =>
      request<ReadingCorrectionResponse>(`/stations/${node_id}/shifts/${shift_id}/readings/${reading_id}/correct`, {
        method: "POST",
        body: JSON.stringify(body),
        token,
      }),
    close: (token: string, node_id: string, shift_id: string, body: ShiftCloseRequest) =>
      request<ShiftSalesResponse>(`/stations/${node_id}/shifts/${shift_id}/close`, {
        method: "POST",
        body: JSON.stringify(body),
        token,
      }),
    verify: (token: string, node_id: string, shift_id: string) =>
      request<ShiftResponse>(`/stations/${node_id}/shifts/${shift_id}/verify`, {
        method: "POST",
        token,
      }),
  },

  // ── Fuel Receipts ────────────────────────────────────────────────

  stationReceipts: {
    list: (token: string, node_id: string) =>
      request<FuelReceiptResponse[]>(`/stations/${node_id}/receipts`, { token }),
    create: (token: string, node_id: string, body: FuelReceiptCreate) =>
      request<FuelReceiptResponse>(`/stations/${node_id}/receipts`, {
        method: "POST",
        body: JSON.stringify(body),
        token,
      }),
    verify: (token: string, node_id: string, receipt_id: string) =>
      request<FuelReceiptResponse>(`/stations/${node_id}/receipts/${receipt_id}/verify`, {
        method: "POST",
        token,
      }),
    finalize: (token: string, node_id: string, receipt_id: string) =>
      request<FuelReceiptResponse>(`/stations/${node_id}/receipts/${receipt_id}/finalize`, {
        method: "POST",
        token,
      }),
  },

  // ── Credit ───────────────────────────────────────────────────────

  stationCredit: {
    listCustomers: (token: string, node_id: string) =>
      request<CreditCustomerResponse[]>(`/stations/${node_id}/credit/customers`, { token }),
    createCustomer: (token: string, node_id: string, body: CreditCustomerCreate) =>
      request<CreditCustomerResponse>(`/stations/${node_id}/credit/customers`, {
        method: "POST",
        body: JSON.stringify(body),
        token,
      }),
    addTransaction: (token: string, node_id: string, customer_id: string, body: CreditTransactionCreate) =>
      request<CreditTransactionResponse>(`/stations/${node_id}/credit/customers/${customer_id}/transactions`, {
        method: "POST",
        body: JSON.stringify(body),
        token,
      }),
    recordPayment: (token: string, node_id: string, customer_id: string, body: CreditPaymentCreate) =>
      request<CreditPaymentResponse>(`/stations/${node_id}/credit/customers/${customer_id}/payments`, {
        method: "POST",
        body: JSON.stringify(body),
        token,
      }),
  },

  // ── Compliance ───────────────────────────────────────────────────

  stationCompliance: {
    list: (token: string, node_id: string) =>
      request<ComplianceItemResponse[]>(`/stations/${node_id}/compliance`, { token }),
    create: (token: string, node_id: string, body: ComplianceItemCreate) =>
      request<ComplianceItemResponse>(`/stations/${node_id}/compliance`, {
        method: "POST",
        body: JSON.stringify(body),
        token,
      }),
    listExpiring: (token: string, node_id: string) =>
      request<ComplianceItemResponse[]>(`/stations/${node_id}/compliance/expiring`, { token }),
  },

  // ── Maintenance ──────────────────────────────────────────────────

  stationMaintenance: {
    list: (token: string, node_id: string) =>
      request<MaintenanceRequestResponse[]>(`/stations/${node_id}/maintenance`, { token }),
    create: (token: string, node_id: string, body: MaintenanceRequestCreate) =>
      request<MaintenanceRequestResponse>(`/stations/${node_id}/maintenance`, {
        method: "POST",
        body: JSON.stringify(body),
        token,
      }),
    updateStatus: (token: string, node_id: string, request_id: string, status: string, actual_cost?: number) =>
      request<MaintenanceRequestResponse>(`/stations/${node_id}/maintenance/${request_id}/status?actual_cost=${actual_cost ?? ""}`, {
        method: "PATCH",
        token,
      }),
  },

  // ── Station Audit ────────────────────────────────────────────────

  stationAudit: {
    list: (token: string, node_id: string) =>
      request<StationAuditResponse[]>(`/stations/${node_id}/audits`, { token }),
    create: (token: string, node_id: string, body: StationAuditCreate) =>
      request<StationAuditResponse>(`/stations/${node_id}/audits`, {
        method: "POST",
        body: JSON.stringify(body),
        token,
      }),
    addFinding: (token: string, node_id: string, audit_id: string, body: AuditFindingCreate) =>
      request<AuditFindingResponse>(`/stations/${node_id}/audits/${audit_id}/findings`, {
        method: "POST",
        body: JSON.stringify(body),
        token,
      }),
    updateStatus: (token: string, node_id: string, audit_id: string, status: string) =>
      request<StationAuditResponse>(`/stations/${node_id}/audits/${audit_id}/status`, {
        method: "PATCH",
        token,
      }),
  },

  // ── Platform Control ─────────────────────────────────────────────

  platform: {
    stats: (token: string) =>
      request<PlatformStatsResponse>("/platform/stats", { token }),
    tenants: (token: string) =>
      request<TenantSummaryResponse[]>("/platform/tenants", { token }),
    createTenant: (token: string, body: { name: string; slug: string; tenant_type: string }) =>
      request<TenantSummaryResponse>("/platform/tenants", {
        method: "POST",
        body: JSON.stringify(body),
        token,
      }),
  },

  // ── Phase 2: Distribution Network ────────────────────────────────

  network: {
    listAgreements: (token: string, relationship_id?: string) =>
      request<PartnerAgreementResponse[]>(
        `/network/agreements${relationship_id ? `?relationship_id=${relationship_id}` : ""}`,
        { token },
      ),
    createAgreement: (token: string, body: PartnerAgreementCreate) =>
      request<PartnerAgreementResponse>("/network/agreements", {
        method: "POST",
        body: JSON.stringify(body),
        token,
      }),
    getCreditProfile: (token: string, partner_id: string) =>
      request<CreditProfileResponse | null>(`/network/credit-profiles/${partner_id}`, { token }),
    listBankGuarantees: (token: string, partner_id?: string) =>
      request<BankGuaranteeResponse[]>(
        `/network/bank-guarantees${partner_id ? `?partner_id=${partner_id}` : ""}`,
        { token },
      ),
    registerBankGuarantee: (
      token: string,
      body: {
        partner_id: string;
        bg_number: string;
        issuing_bank: string;
        amount: number;
        valid_from: string;
        expiry_date: string;
      },
    ) =>
      request<BankGuaranteeResponse>("/network/bank-guarantees", {
        method: "POST",
        body: JSON.stringify(body),
        token,
      }),
  },

  pricing: {
    listBuildups: (token: string) =>
      request<PriceBuildUpResponse[]>("/pricing/buildups", { token }),
    createBuildup: (token: string, body: PriceBuildUpCreate) =>
      request<PriceBuildUpResponse>("/pricing/buildups", {
        method: "POST",
        body: JSON.stringify(body),
        token,
      }),
    listTaxRules: (token: string) =>
      request<TaxRuleResponse[]>("/pricing/tax-rules", { token }),
    listMarginSchedules: (token: string) =>
      request<MarginScheduleResponse[]>("/pricing/margin-schedules", { token }),
    calculate: (token: string, body: PriceCalculationRequest) =>
      request<PriceCalculationResponse>("/pricing/calculate", {
        method: "POST",
        body: JSON.stringify(body),
        token,
      }),
  },

  indents: {
    list: (token: string, status?: string) =>
      request<IndentResponse[]>(`/indents${status ? `?status=${status}` : ""}`, { token }),
    create: (token: string, body: IndentCreate) =>
      request<IndentResponse>("/indents", {
        method: "POST",
        body: JSON.stringify(body),
        token,
      }),
    transition: (token: string, indent_id: string, target_status: string, cancellation_reason?: string) =>
      request<IndentResponse>(`/indents/${indent_id}/transition`, {
        method: "POST",
        body: JSON.stringify({ target_status, cancellation_reason }),
        token,
      }),
  },

  commercial: {
    getLedger: (token: string, partner_id: string) =>
      request<PartyLedgerEntryResponse[]>(`/commercial/ledger/${partner_id}`, { token }),
    getBalance: (token: string, partner_id: string) =>
      request<{ partner_id: string; running_balance: string }>(`/commercial/balance/${partner_id}`, { token }),
    listInvoices: (token: string, partner_id?: string) =>
      request<CommercialInvoiceResponse[]>(
        `/commercial/invoices${partner_id ? `?partner_id=${partner_id}` : ""}`,
        { token },
      ),
    generateInvoice: (token: string, indent_id: string, partner_id: string, credit_days = 15) =>
      request<CommercialInvoiceResponse>("/commercial/invoices/generate", {
        method: "POST",
        body: JSON.stringify({ indent_id, partner_id, credit_days }),
        token,
      }),
    recordPayment: (token: string, body: CommercialPaymentCreate) =>
      request<CommercialPaymentResponse>("/commercial/payments", {
        method: "POST",
        body: JSON.stringify(body),
        token,
      }),
  },

  // ── Phase 3: Enterprise & Commercial Operations ──────────────────

  enterprise: {
    summary: (token: string) =>
      request<EnterpriseSummaryResponse>("/enterprise/summary", { token }),
    nodes: (token: string) =>
      request<NodeSummaryResponse[]>("/enterprise/nodes", { token }),
  },

  commercialOps: {
    listAccounts: (token: string) =>
      request<B2BAccountResponse[]>("/commercial-ops/accounts", { token }),
    createAccount: (token: string, body: { account_code: string; company_name: string; credit_limit: number; tax_id?: string }) =>
      request<B2BAccountResponse>("/commercial-ops/accounts", {
        method: "POST",
        body: JSON.stringify(body),
        token,
      }),
    listVehicles: (token: string, account_id?: string) =>
      request<FleetVehicleResponse[]>(`/commercial-ops/vehicles${account_id ? `?account_id=${account_id}` : ""}`, { token }),
    registerVehicle: (token: string, body: { account_id: string; registration_number: string; vehicle_type: string; monthly_limit_litres: number }) =>
      request<FleetVehicleResponse>("/commercial-ops/vehicles", {
        method: "POST",
        body: JSON.stringify(body),
        token,
      }),
    listCards: (token: string, account_id?: string) =>
      request<FuelCardResponse[]>(`/commercial-ops/cards${account_id ? `?account_id=${account_id}` : ""}`, { token }),
    issueCard: (token: string, body: { account_id: string; card_number: string; vehicle_id?: string; daily_limit_amount: number }) =>
      request<FuelCardResponse>("/commercial-ops/cards", {
        method: "POST",
        body: JSON.stringify(body),
        token,
      }),
    updateCardStatus: (token: string, card_id: string, status: "ACTIVE" | "BLOCKED") =>
      request<FuelCardResponse>(`/commercial-ops/cards/${card_id}/status`, {
        method: "PATCH",
        body: JSON.stringify({ status }),
        token,
      }),
    listContracts: (token: string) =>
      request<BulkSupplyContractResponse[]>("/commercial-ops/contracts", { token }),
    listAuthorizations: (token: string, account_id?: string) =>
      request<FleetDispenseAuthResponse[]>(`/commercial-ops/authorizations${account_id ? `?account_id=${account_id}` : ""}`, { token }),
    authorizeDispense: (token: string, body: { account_id: string; node_id: string; product_id: string; quantity_litres: number; unit_price: number; vehicle_id?: string; card_id?: string }) =>
      request<FleetDispenseAuthResponse>("/commercial-ops/authorizations", {
        method: "POST",
        body: JSON.stringify(body),
        token,
      }),
    getLedger: (token: string, account_id: string) =>
      request<B2BLedgerEntryResponse[]>(`/commercial-ops/ledger/${account_id}`, { token }),
    recordPayment: (token: string, body: { account_id: string; amount: number; reference_number: string }) =>
      request<B2BLedgerEntryResponse>("/commercial-ops/payments", {
        method: "POST",
        body: JSON.stringify(body),
        token,
      }),
  },

  logistics: {
    listLoadings: (token: string) =>
      request<TerminalLoadingResponse[]>("/logistics/loadings", { token }),
    createLoading: (token: string, body: { loading_number: string; terminal_node_id: string; product_id: string; loaded_qty_kl: number; density_at_loading?: number; vehicle_number: string; driver_name: string; driver_license?: string; loading_date: string; seal_number?: string }) =>
      request<TerminalLoadingResponse>("/logistics/loadings", {
        method: "POST",
        body: JSON.stringify(body),
        token,
      }),
    updateLoadingStatus: (token: string, loadingId: string, statusVal: string) =>
      request<TerminalLoadingResponse>(`/logistics/loadings/${loadingId}/status?status_val=${statusVal}`, {
        method: "PATCH",
        token,
      }),
    listTrips: (token: string) =>
      request<TankerTripOrderResponse[]>("/logistics/trips", { token }),
    createTrip: (token: string, body: { trip_number: string; loading_id: string; destination_node_id: string; planned_qty_kl: number; origin_location?: string; destination_location?: string; estimated_arrival?: string }) =>
      request<TankerTripOrderResponse>("/logistics/trips", {
        method: "POST",
        body: JSON.stringify(body),
        token,
      }),
    dispatchTrip: (token: string, tripId: string, body: { dispatched_qty_kl?: number; actual_departure?: string; dispatch_notes?: string }) =>
      request<TankerTripOrderResponse>(`/logistics/trips/${tripId}/dispatch`, {
        method: "POST",
        body: JSON.stringify(body),
        token,
      }),
    updateTripStatus: (token: string, tripId: string, body: { status: string; actual_arrival?: string }) =>
      request<TankerTripOrderResponse>(`/logistics/trips/${tripId}/status`, {
        method: "PATCH",
        body: JSON.stringify(body),
        token,
      }),
    listCustody: (token: string) =>
      request<CustodyTransferResponse[]>("/logistics/custody", { token }),
    createCustody: (token: string, body: { transfer_number: string; trip_id: string; receiving_node_id: string; received_qty_kl: number; density_at_receipt?: number; temperature_celsius?: number; outcome?: string; rejection_reason?: string; received_by: string; transfer_date: string; seal_intact?: boolean }) =>
      request<CustodyTransferResponse>("/logistics/custody", {
        method: "POST",
        body: JSON.stringify(body),
        token,
      }),
    listTransitLosses: (token: string) =>
      request<TransitLossResponse[]>("/logistics/transit-losses", { token }),
    updateLossNotes: (token: string, lossId: string, notes: string) =>
      request<TransitLossResponse>(`/logistics/transit-losses/${lossId}/notes`, {
        method: "PATCH",
        body: JSON.stringify({ investigation_notes: notes }),
        token,
      }),
  },

  refinery: {
    listCargoes: (token: string) =>
      request<CrudeCargoResponse[]>("/refinery/cargoes", { token }),
    createCargo: (token: string, body: { cargo_number: string; crude_grade: string; vessel_name?: string; bl_quantity_mt?: number; bl_quantity_bbl?: number; api_gravity?: number; sulphur_pct?: number; laycan_start?: string; laycan_end?: string; notes?: string }) =>
      request<CrudeCargoResponse>("/refinery/cargoes", { method: "POST", body: JSON.stringify(body), token }),
    updateCargoStatus: (token: string, cargoId: string, body: { status: string; shore_received_mt?: number; discharge_date?: string }) =>
      request<CrudeCargoResponse>(`/refinery/cargoes/${cargoId}/status`, { method: "PATCH", body: JSON.stringify(body), token }),
    listRuns: (token: string) =>
      request<RefineryRunResponse[]>("/refinery/runs", { token }),
    createRun: (token: string, body: { run_number: string; crude_grade: string; crude_charged_mt: number; run_start: string; cargo_id?: string; notes?: string }) =>
      request<RefineryRunResponse>("/refinery/runs", { method: "POST", body: JSON.stringify(body), token }),
    completeRun: (token: string, runId: string, body: { run_end: string; yield_petrol_mt?: number; yield_diesel_mt?: number; yield_atf_mt?: number; yield_lpg_mt?: number; yield_fuel_oil_mt?: number; yield_other_mt?: number; fuel_and_loss_mt?: number }) =>
      request<RefineryRunResponse>(`/refinery/runs/${runId}/complete`, { method: "POST", body: JSON.stringify(body), token }),
    listBatches: (token: string) =>
      request<ProductBatchResponse[]>("/refinery/batches", { token }),
    createBatch: (token: string, body: { batch_number: string; product_id: string; quantity_mt: number; quantity_kl?: number; density_at_15c?: number; production_date: string; run_id?: string }) =>
      request<ProductBatchResponse>("/refinery/batches", { method: "POST", body: JSON.stringify(body), token }),
    recordQualityDecision: (token: string, batchId: string, body: { quality_status: string; lab_result_summary?: string; hold_reason?: string }) =>
      request<ProductBatchResponse>(`/refinery/batches/${batchId}/quality`, { method: "PATCH", body: JSON.stringify(body), token }),
    listDeals: (token: string) =>
      request<TradeDealResponse[]>("/refinery/deals", { token }),
    createDeal: (token: string, body: { deal_number: string; deal_type: "PURCHASE" | "SALE"; counterparty_name: string; product_id: string; quantity_mt: number; currency?: string; price_basis?: string; incoterms?: string; unit_price?: number; delivery_window_start?: string; delivery_window_end?: string }) =>
      request<TradeDealResponse>("/refinery/deals", { method: "POST", body: JSON.stringify(body), token }),
    confirmDeal: (token: string, dealId: string) =>
      request<TradeDealResponse>(`/refinery/deals/${dealId}/confirm`, { method: "POST", token }),
    listCustoms: (token: string, dealId?: string) =>
      request<CustomsEntryResponse[]>(`/refinery/customs${dealId ? `?deal_id=${dealId}` : ""}`, { token }),
    createCustomsEntry: (token: string, body: { entry_number: string; deal_id: string; entry_type: "IMPORT" | "EXPORT"; declared_quantity_mt: number; declared_value?: number; currency?: string; duty_amount?: number; port_of_entry?: string; filing_date?: string }) =>
      request<CustomsEntryResponse>("/refinery/customs", { method: "POST", body: JSON.stringify(body), token }),
    backwardTrace: (token: string, batchId: string) =>
      request<BatchGenealogyLinkResponse[]>(`/refinery/genealogy/backward/${batchId}`, { token }),
    forwardTrace: (token: string, cargoId: string) =>
      request<BatchGenealogyLinkResponse[]>(`/refinery/genealogy/forward/${cargoId}`, { token }),
  },

  analytics: {
    getLossSummary: (token: string, days = 30) =>
      request<Record<string, unknown>>(`/analytics/loss-summary?days=${days}`, { token }),
    getLossOutliers: (token: string) =>
      request<Record<string, unknown>>("/analytics/loss-outliers", { token }),
    getMeterAnomalies: (token: string) =>
      request<Record<string, unknown>>("/analytics/meter-anomalies", { token }),
    getDemandForecast: (token: string, node_id?: string) =>
      request<Record<string, unknown>>(`/analytics/demand-forecast${node_id ? `?node_id=${node_id}` : ""}`, { token }),
    getMargins: (token: string) =>
      request<Record<string, unknown>>("/analytics/margins", { token }),
    getScorecards: (token: string) =>
      request<Record<string, unknown>>("/analytics/scorecards", { token }),
    getScorecard: (token: string, partnerId: string) =>
      request<Record<string, unknown>>(`/analytics/scorecards/${partnerId}`, { token }),
    nlQuery: (token: string, question: string) =>
      request<Record<string, unknown>>("/analytics/query", { method: "POST", body: JSON.stringify({ question }), token }),
    listReports: (token: string) =>
      request<Record<string, unknown>>("/analytics/reports", { token }),
    runReport: (token: string, report_name: string, params: Record<string, unknown> = {}, format = "json") =>
      request<Record<string, unknown>>("/analytics/reports/run", { method: "POST", body: JSON.stringify({ report_name, params, format }), token }),
  },
};

// ── Station Types ──────────────────────────────────────────────────

export interface DispenserCreate {
  code: string;
  label: string;
}

export interface DispenserResponse {
  id: string;
  tenant_id: string;
  node_id: string;
  code: string;
  label: string;
  created_at: string;
  updated_at: string;
}

export interface NozzleCreate {
  code: string;
  label: string;
  product_id: string;
  meter_rollover_limit?: number;
}

export interface NozzleResponse {
  id: string;
  tenant_id: string;
  dispenser_id: string;
  product_id: string;
  code: string;
  label: string;
  created_at: string;
  updated_at: string;
}

export interface StorageTankCreate {
  code: string;
  label: string;
  product_id: string;
  capacity_litres: number;
}

export interface StorageTankResponse {
  id: string;
  tenant_id: string;
  node_id: string;
  product_id: string;
  code: string;
  label: string;
  capacity_litres: number;
  created_at: string;
  updated_at: string;
}

export interface StationPriceCreate {
  product_id: string;
  grade_id?: string;
  selling_price: number;
  currency?: string;
  effective_from: string;
  effective_to?: string;
}

export interface StationPriceResponse {
  id: string;
  tenant_id: string;
  node_id: string;
  product_id: string;
  grade_id?: string;
  selling_price: number;
  currency: string;
  effective_from: string;
  effective_to?: string;
  created_at: string;
}

export interface ShiftCreate {
  shift_number: string;
  assigned_to?: string;
}

export interface ShiftResponse {
  id: string;
  tenant_id: string;
  node_id: string;
  shift_number: string;
  status: string;
  assigned_to?: string;
  open_time?: string;
  close_time?: string;
  created_at: string;
  updated_at: string;
}

export interface MeterReadingCreate {
  nozzle_id: string;
  reading_type: "OPENING" | "CLOSING";
  reading_value: number;
}

export interface MeterReadingResponse {
  id: string;
  tenant_id: string;
  shift_id: string;
  nozzle_id: string;
  reading_type: string;
  reading_value: number;
  recorded_by?: string;
  recorded_at: string;
  is_corrected: boolean;
}

export interface ReadingCorrectionCreate {
  corrected_value: number;
  reason: string;
}

export interface ReadingCorrectionResponse {
  id: string;
  tenant_id: string;
  reading_id: string;
  original_value: number;
  corrected_value: number;
  reason: string;
  corrected_by?: string;
  verified_by?: string;
  created_at: string;
}

export interface PaymentBreakdownCreate {
  payment_method: string;
  amount: number;
}

export interface ShiftCloseRequest {
  actual_cash: number;
  payment_breakdown: PaymentBreakdownCreate[];
}

export interface ShiftSalesResponse {
  id: string;
  shift_id: string;
  total_volume_litres: number;
  expected_cash: number;
  actual_cash: number;
  variance: number;
  has_exception: boolean;
  created_at: string;
}

export interface FuelReceiptCreate {
  receipt_number: string;
  product_id: string;
  receiving_tank_id: string;
  supplier_name: string;
  tanker_number?: string;
  ordered_qty: number;
  delivered_qty: number;
  received_qty: number;
  uom_code: string;
  receipt_date: string;
}

export interface FuelReceiptResponse {
  id: string;
  tenant_id: string;
  node_id: string;
  product_id: string;
  receiving_tank_id: string;
  receipt_number: string;
  supplier_name: string;
  tanker_number?: string;
  ordered_qty: number;
  delivered_qty: number;
  received_qty: number;
  uom_code: string;
  status: string;
  received_by?: string;
  verified_by?: string;
  receipt_date: string;
  created_at: string;
  updated_at: string;
}

export interface CreditCustomerCreate {
  name: string;
  account_code: string;
  credit_limit: number;
}

export interface CreditCustomerResponse {
  id: string;
  tenant_id: string;
  node_id: string;
  name: string;
  account_code: string;
  credit_limit: number;
  is_active: boolean;
  current_utilisation: number;
  created_at: string;
  updated_at: string;
}

export interface CreditTransactionCreate {
  amount: number;
  volume_litres?: number;
  shift_id?: string;
  description?: string;
}

export interface CreditTransactionResponse {
  id: string;
  tenant_id: string;
  customer_id: string;
  shift_id?: string;
  amount: number;
  volume_litres?: number;
  description?: string;
  created_by?: string;
  created_at: string;
}

export interface CreditPaymentCreate {
  amount: number;
  payment_method: string;
  reference?: string;
}

export interface CreditPaymentResponse {
  id: string;
  tenant_id: string;
  customer_id: string;
  amount: number;
  payment_method: string;
  reference?: string;
  received_by?: string;
  created_at: string;
}

export interface ComplianceItemCreate {
  item_type: string;
  authority: string;
  reference_number?: string;
  issue_date?: string;
  expiry_date?: string;
  alert_days?: number;
  document_id?: string;
}

export interface ComplianceItemResponse {
  id: string;
  tenant_id: string;
  node_id: string;
  item_type: string;
  authority: string;
  reference_number?: string;
  issue_date?: string;
  expiry_date?: string;
  alert_days: number;
  is_active: boolean;
  created_at: string;
  updated_at: string;
}

export interface MaintenanceRequestCreate {
  request_number: string;
  maintenance_type: "PREVENTIVE" | "CORRECTIVE";
  asset_type: string;
  asset_id?: string;
  description: string;
  vendor?: string;
  estimated_cost?: number;
}

export interface MaintenanceRequestResponse {
  id: string;
  tenant_id: string;
  node_id: string;
  request_number: string;
  maintenance_type: string;
  status: string;
  asset_type: string;
  asset_id?: string;
  description: string;
  vendor?: string;
  estimated_cost?: number;
  actual_cost?: number;
  reported_by?: string;
  assigned_to?: string;
  created_at: string;
  updated_at: string;
}

export interface StationAuditCreate {
  audit_number: string;
  audit_date: string;
}

export interface StationAuditResponse {
  id: string;
  tenant_id: string;
  node_id: string;
  audit_number: string;
  status: string;
  conducted_by?: string;
  audit_date: string;
  created_at: string;
  updated_at: string;
}

export interface AuditFindingCreate {
  category: "FUEL" | "METER" | "SALES" | "PAYMENT" | "CREDIT" | "DOCUMENT" | "OPERATIONS";
  description: string;
  system_value?: number;
  observed_value?: number;
  variance?: number;
  evidence?: string;
  corrective_action?: string;
}

export interface AuditFindingResponse {
  id: string;
  tenant_id: string;
  audit_id: string;
  category: string;
  description: string;
  system_value?: number;
  observed_value?: number;
  variance?: number;
  evidence?: string;
  corrective_action?: string;
  closed_at?: string;
  created_at: string;
}

// ── Platform Control Types ─────────────────────────────────────────

export interface PlatformStatsResponse {
  active_tenants: number;
  active_sessions: number;
  api_errors_1h: number;
  pending_migrations: number;
  system_version: string;
}

export interface TenantSummaryResponse {
  id: string;
  name: string;
  slug: string;
  tenant_type: string;
  status: string;
}

// ── Phase 2: Distribution Network Types ────────────────────────────

export interface PartnerAgreementCreate {
  relationship_id: string;
  agreement_number: string;
  agreement_type: "DEALERSHIP" | "DISTRIBUTORSHIP" | "SUB_DEALERSHIP" | "SUPPLY_CONTRACT";
  validity_start: string;
  validity_end?: string;
  terms_and_conditions?: string;
}

export interface PartnerAgreementResponse {
  id: string;
  tenant_id: string;
  relationship_id: string;
  agreement_number: string;
  agreement_type: string;
  status: string;
  validity_start: string;
  validity_end?: string;
  terms_and_conditions?: string;
  created_at: string;
}

export interface CreditProfileResponse {
  id: string;
  partner_id: string;
  credit_limit: string;
  credit_days: number;
  temporary_enhancement_limit?: string;
  enhancement_expiry?: string;
  is_blocked_overdue: boolean;
  status: string;
}

export interface BankGuaranteeResponse {
  id: string;
  partner_id: string;
  bg_number: string;
  issuing_bank: string;
  amount: string;
  valid_from: string;
  expiry_date: string;
  status: string;
}

export interface PriceBuildUpCreate {
  product_id: string;
  location_node_id: string;
  base_rate: number;
  freight_rate: number;
  dealer_margin: number;
}

export interface PriceBuildUpResponse {
  id: string;
  product_id: string;
  location_node_id: string;
  base_rate_per_litre: string;
  freight_rate_per_litre: string;
  dealer_margin_per_litre: string;
  effective_from: string;
  status: string;
}

export interface TaxRuleResponse {
  id: string;
  jurisdiction_code: string;
  product_id: string;
  tax_type: string;
  rate_type: string;
  rate_value: string;
  is_active: boolean;
}

export interface MarginScheduleResponse {
  id: string;
  product_id: string;
  slab_min_kl: string;
  slab_max_kl?: string;
  margin_rate_per_litre: string;
}

export interface PriceCalculationRequest {
  product_id: string;
  location_node_id: string;
  jurisdiction_code: string;
  quantity_litres: number;
}

export interface PriceCalculationResponse {
  unit_base_rate: string;
  unit_gross_price: string;
  base_total: string;
  tax_total: string;
  gross_total: string;
  taxes: Record<string, string>;
}

export interface IndentItemCreate {
  product_id: string;
  requested_quantity_litres: number;
  unit_price: number;
  tax_amount: number;
}

export interface IndentCreate {
  source_node_id: string;
  destination_node_id: string;
  requested_delivery_date: string;
  partner_id?: string;
  items: IndentItemCreate[];
}

export interface IndentItemResponse {
  id: string;
  product_id: string;
  requested_quantity_litres: string;
  allocated_quantity_litres: string;
  unit_price: string;
  tax_amount: string;
  total_amount: string;
}

export interface IndentResponse {
  id: string;
  indent_number: string;
  source_node_id: string;
  destination_node_id: string;
  partner_id?: string;
  status: string;
  requested_delivery_date: string;
  total_volume_litres: string;
  estimated_amount: string;
  items: IndentItemResponse[];
  created_at: string;
}

export interface PartyLedgerEntryResponse {
  id: string;
  partner_id: string;
  entry_date: string;
  entry_type: string;
  document_number: string;
  debit_amount: string;
  credit_amount: string;
  running_balance: string;
  reference_details?: string;
  created_at: string;
}

export interface CommercialInvoiceResponse {
  id: string;
  partner_id: string;
  indent_id?: string;
  invoice_number: string;
  invoice_date: string;
  due_date: string;
  subtotal_amount: string;
  tax_amount: string;
  total_amount: string;
  paid_amount: string;
  status: string;
}

export interface CommercialPaymentCreate {
  partner_id: string;
  payment_method: "BANK_TRANSFER" | "ADVANCE" | "CHEQUE" | "UPI";
  amount: number;
  reference_number?: string;
  invoice_id?: string;
}

export interface CommercialPaymentResponse {
  id: string;
  payment_number: string;
  payment_date: string;
  payment_method: string;
  amount: string;
  reference_number?: string;
}

// ── Phase 3: Enterprise & Commercial Types ─────────────────────────

export interface EnterpriseSummaryResponse {
  business_units: number;
  legal_entities: number;
  regions: number;
  active_nodes: number;
  partner_relationships: number;
}

export interface NodeSummaryResponse {
  id: string;
  name: string;
  code: string;
  node_type: string;
}

export interface B2BAccountResponse {
  id: string;
  account_code: string;
  company_name: string;
  tax_id?: string;
  credit_limit: string;
  current_balance: string;
  billing_cycle_days: number;
  status: string;
}

export interface FleetVehicleResponse {
  id: string;
  account_id: string;
  registration_number: string;
  vehicle_type: string;
  allowed_product_codes: string[];
  monthly_limit_litres: string;
  status: string;
}

export interface FuelCardResponse {
  id: string;
  account_id: string;
  vehicle_id?: string;
  card_number: string;
  daily_limit_amount: string;
  status: string;
}

export interface BulkSupplyContractResponse {
  id: string;
  account_id: string;
  product_id: string;
  contract_number: string;
  committed_volume_kl: string;
  contracted_rate_per_litre: string;
  valid_from: string;
  valid_to?: string;
  status: string;
}

export interface FleetDispenseAuthResponse {
  id: string;
  auth_code: string;
  account_id: string;
  vehicle_id?: string;
  card_id?: string;
  quantity_litres: string;
  unit_price: string;
  total_amount: string;
  status: string;
  created_at: string;
}

export interface B2BLedgerEntryResponse {
  id: string;
  account_id: string;
  entry_date: string;
  entry_type: string;
  document_number: string;
  debit_amount: string;
  credit_amount: string;
  running_balance: string;
  description?: string;
  created_at: string;
}

// ── Supply & Logistics Types (Phase 4) ──────────────────────────────

export interface TerminalLoadingResponse {
  id: string;
  tenant_id: string;
  loading_number: string;
  terminal_node_id: string;
  product_id: string;
  loaded_qty_kl: number;
  density_at_loading?: number;
  vehicle_number: string;
  driver_name: string;
  driver_license?: string;
  loading_date: string;
  status: string;
  seal_number?: string;
  created_by: string;
  created_at: string;
  updated_at: string;
}

export interface TankerTripOrderResponse {
  id: string;
  tenant_id: string;
  trip_number: string;
  loading_id: string;
  destination_node_id: string;
  planned_qty_kl: number;
  dispatched_qty_kl?: number;
  origin_location?: string;
  destination_location?: string;
  estimated_arrival?: string;
  actual_departure?: string;
  actual_arrival?: string;
  status: string;
  dispatcher_id?: string;
  dispatch_notes?: string;
  created_at: string;
  updated_at: string;
}

export interface CustodyTransferResponse {
  id: string;
  tenant_id: string;
  transfer_number: string;
  trip_id: string;
  receiving_node_id: string;
  received_qty_kl: number;
  density_at_receipt?: number;
  temperature_celsius?: number;
  outcome: string;
  rejection_reason?: string;
  received_by: string;
  transfer_date: string;
  seal_intact: boolean;
  created_at: string;
}

export interface TransitLossResponse {
  id: string;
  tenant_id: string;
  custody_id: string;
  loaded_qty_kl: number;
  received_qty_kl: number;
  loss_qty_kl: number;
  loss_pct: number;
  allowable_loss_pct: number;
  is_excess: boolean;
  investigation_notes?: string;
  created_at: string;
}

// ── Phase 5: Refinery & Trade Types ────────────────────────────────────────

export interface CrudeCargoResponse {
  id: string;
  tenant_id: string;
  cargo_number: string;
  crude_grade: string;
  vessel_name?: string;
  voyage_number?: string;
  load_port?: string;
  discharge_port?: string;
  bl_quantity_mt?: string;
  bl_quantity_bbl?: string;
  shore_received_mt?: string;
  outturn_loss_mt?: string;
  api_gravity?: string;
  sulphur_pct?: string;
  laycan_start?: string;
  laycan_end?: string;
  discharge_date?: string;
  status: string;
  notes?: string;
  created_at: string;
  updated_at: string;
}

export interface RefineryRunResponse {
  id: string;
  tenant_id: string;
  run_number: string;
  cargo_id?: string;
  crude_grade: string;
  crude_charged_mt: string;
  run_start: string;
  run_end?: string;
  status: string;
  yield_petrol_mt?: string;
  yield_diesel_mt?: string;
  yield_atf_mt?: string;
  yield_lpg_mt?: string;
  yield_fuel_oil_mt?: string;
  yield_other_mt?: string;
  fuel_and_loss_mt?: string;
  mass_balance_variance_mt?: string;
  notes?: string;
  created_at: string;
  updated_at: string;
}

export interface ProductBatchResponse {
  id: string;
  tenant_id: string;
  batch_number: string;
  run_id?: string;
  product_id: string;
  quantity_mt: string;
  quantity_kl?: string;
  density_at_15c?: string;
  lab_result_summary?: string;
  quality_status: string;
  released_by?: string;
  released_at?: string;
  hold_reason?: string;
  production_date: string;
  created_at: string;
  updated_at: string;
}

export interface TradeDealResponse {
  id: string;
  tenant_id: string;
  deal_number: string;
  deal_type: string;
  counterparty_name: string;
  product_id: string;
  quantity_mt: string;
  quantity_tolerance_pct?: string;
  price_basis?: string;
  incoterms?: string;
  currency: string;
  unit_price?: string;
  delivery_window_start?: string;
  delivery_window_end?: string;
  status: string;
  notes?: string;
  created_at: string;
  updated_at: string;
}

export interface CustomsEntryResponse {
  id: string;
  tenant_id: string;
  entry_number: string;
  deal_id: string;
  entry_type: string;
  declared_quantity_mt: string;
  declared_value?: string;
  currency: string;
  duty_amount?: string;
  port_of_entry?: string;
  filing_date?: string;
  clearance_date?: string;
  status: string;
  notes?: string;
  created_at: string;
  updated_at: string;
}

export interface BatchGenealogyLinkResponse {
  id: string;
  tenant_id: string;
  batch_id: string;
  cargo_id?: string;
  run_id?: string;
  loading_id?: string;
  trip_id?: string;
  custody_id?: string;
  blend_proportion_pct?: string;
  blend_confidence?: string;
  is_on_hold: boolean;
  hold_reason?: string;
  hold_raised_at?: string;
  created_at: string;
}

// ── Phase 6: Intelligence & Analytics ──────────────────────────────
// (analytics client is appended to the api object via module augmentation below)

export const analyticsApi = {
  getLossSummary: (token: string, days = 30) =>
    fetch(`${BASE}/analytics/loss-summary?days=${days}`, { headers: { Authorization: `Bearer ${token}` } }).then((r) => r.json()),
  getLossOutliers: (token: string) =>
    fetch(`${BASE}/analytics/loss-outliers`, { headers: { Authorization: `Bearer ${token}` } }).then((r) => r.json()),
  getMeterAnomalies: (token: string) =>
    fetch(`${BASE}/analytics/meter-anomalies`, { headers: { Authorization: `Bearer ${token}` } }).then((r) => r.json()),
  getDemandForecast: (token: string, node_id?: string) =>
    fetch(`${BASE}/analytics/demand-forecast${node_id ? `?node_id=${node_id}` : ""}`, { headers: { Authorization: `Bearer ${token}` } }).then((r) => r.json()),
  getMargins: (token: string) =>
    fetch(`${BASE}/analytics/margins`, { headers: { Authorization: `Bearer ${token}` } }).then((r) => r.json()),
  getScorecards: (token: string) =>
    fetch(`${BASE}/analytics/scorecards`, { headers: { Authorization: `Bearer ${token}` } }).then((r) => r.json()),
  getScorecard: (token: string, partnerId: string) =>
    fetch(`${BASE}/analytics/scorecards/${partnerId}`, { headers: { Authorization: `Bearer ${token}` } }).then((r) => r.json()),
  nlQuery: (token: string, question: string) =>
    fetch(`${BASE}/analytics/query`, { method: "POST", headers: { Authorization: `Bearer ${token}`, "Content-Type": "application/json" }, body: JSON.stringify({ question }) }).then((r) => r.json()),
  listReports: (token: string) =>
    fetch(`${BASE}/analytics/reports`, { headers: { Authorization: `Bearer ${token}` } }).then((r) => r.json()),
  runReport: (token: string, report_name: string, params: Record<string, unknown> = {}, format = "json") =>
    fetch(`${BASE}/analytics/reports/run`, { method: "POST", headers: { Authorization: `Bearer ${token}`, "Content-Type": "application/json" }, body: JSON.stringify({ report_name, params, format }) }).then((r) => r.json()),
};

// Attach analytics to the api object at runtime
(api as unknown as Record<string, unknown>)["analytics"] = analyticsApi;
