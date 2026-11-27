"use client";

import { useEffect, useState, useCallback } from "react";
import { ProtectedRoute } from "@/components/layout/ProtectedRoute";
import { WorkspaceShell } from "@/components/layout/WorkspaceShell";
import {
  StatCard,
  Card,
  Badge,
  LoadingState,
  ErrorState,
} from "@/components/ui";
import {
  api,
  PartnerAgreementResponse,
  CreditProfileResponse,
  BankGuaranteeResponse,
  PriceBuildUpResponse,
  TaxRuleResponse,
  IndentResponse,
  PartyLedgerEntryResponse,
  CommercialInvoiceResponse,
  PriceCalculationResponse,
} from "@/lib/api";
import { useAuth } from "@/contexts/AuthContext";

const DEMO_PARTNER_ID = "c0000000-0000-0000-0000-000000000001";
const DEMO_DEPOT_ID = "b0000000-0000-0000-0000-000000000002";
const DEMO_STATION_ID = "b0000000-0000-0000-0000-000000000001";
const DEMO_HSD_ID = "d0000000-0000-0000-0000-000000000001";

type TabKey = "overview" | "indents" | "pricing" | "ledger";

const NEXT_INDENT_STATUS: Record<string, { label: string; next: string } | undefined> = {
  INDENT: { label: "Validate", next: "VALIDATION" },
  VALIDATION: { label: "Credit Check", next: "CREDIT_CHECK" },
  CREDIT_CHECK: { label: "Allocate", next: "ALLOCATION" },
  ALLOCATION: { label: "Approve", next: "APPROVAL" },
  APPROVAL: { label: "Issue Dispatch", next: "DISPATCH_ORDER" },
};

export default function NetworkPage() {
  return (
    <ProtectedRoute workspace="network">
      <WorkspaceShell title="Distribution Network">
        <NetworkDashboard />
      </WorkspaceShell>
    </ProtectedRoute>
  );
}

function NetworkDashboard() {
  const { accessToken, isAuthenticated } = useAuth();
  const [activeTab, setActiveTab] = useState<TabKey>("overview");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [actionMsg, setActionMsg] = useState<string | null>(null);

  const [agreements, setAgreements] = useState<PartnerAgreementResponse[]>([]);
  const [creditProfile, setCreditProfile] = useState<CreditProfileResponse | null>(null);
  const [guarantees, setGuarantees] = useState<BankGuaranteeResponse[]>([]);
  const [buildups, setBuildups] = useState<PriceBuildUpResponse[]>([]);
  const [taxRules, setTaxRules] = useState<TaxRuleResponse[]>([]);
  const [indents, setIndents] = useState<IndentResponse[]>([]);
  const [invoices, setInvoices] = useState<CommercialInvoiceResponse[]>([]);
  const [ledger, setLedger] = useState<PartyLedgerEntryResponse[]>([]);
  const [runningBalance, setRunningBalance] = useState<string>("0.0000");

  // Price calculator state
  const [calcQty, setCalcQty] = useState<string>("12000");
  const [calcResult, setCalcResult] = useState<PriceCalculationResponse | null>(null);

  // Create indent state
  const [newIndentQty, setNewIndentQty] = useState<string>("10000");
  const [creatingIndent, setCreatingIndent] = useState(false);

  const fetchAll = useCallback(async () => {
    if (!accessToken) {
      setLoading(false);
      return;
    }
    try {
      const [
        agrRes,
        credRes,
        bgRes,
        pbRes,
        taxRes,
        indRes,
        invRes,
        ledRes,
        balRes,
      ] = await Promise.all([
        api.network.listAgreements(accessToken),
        api.network.getCreditProfile(accessToken, DEMO_PARTNER_ID).catch(() => null),
        api.network.listBankGuarantees(accessToken),
        api.pricing.listBuildups(accessToken),
        api.pricing.listTaxRules(accessToken),
        api.indents.list(accessToken),
        api.commercial.listInvoices(accessToken),
        api.commercial.getLedger(accessToken, DEMO_PARTNER_ID).catch(() => []),
        api.commercial.getBalance(accessToken, DEMO_PARTNER_ID).catch(() => ({ running_balance: "0.0000" })),
      ]);
      setAgreements(agrRes);
      setCreditProfile(credRes);
      setGuarantees(bgRes);
      setBuildups(pbRes);
      setTaxRules(taxRes);
      setIndents(indRes);
      setInvoices(invRes);
      setLedger(ledRes);
      setRunningBalance(balRes.running_balance);
      setError(null);
    } catch (err: any) {
      setError(err.detail || err.message || "Failed to load distribution network data.");
    } finally {
      setLoading(false);
    }
  }, [accessToken]);

  useEffect(() => {
    if (isAuthenticated && accessToken) {
      setLoading(true);
      fetchAll();
    }
  }, [isAuthenticated, accessToken, fetchAll]);

  const handleTransitionIndent = async (indentId: string, nextStatus: string) => {
    if (!accessToken) return;
    try {
      await api.indents.transition(accessToken, indentId, nextStatus);
      setActionMsg(`Indent transitioned to ${nextStatus}`);
      await fetchAll();
    } catch (err: any) {
      setActionMsg(`Error: ${err.detail || err.message}`);
    }
  };

  const handleCreateIndent = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!accessToken) return;
    setCreatingIndent(true);
    try {
      const tomorrow = new Date(Date.now() + 86400000).toISOString().split("T")[0];
      await api.indents.create(accessToken, {
        source_node_id: DEMO_DEPOT_ID,
        destination_node_id: DEMO_STATION_ID,
        requested_delivery_date: tomorrow,
        partner_id: DEMO_PARTNER_ID,
        items: [
          {
            product_id: DEMO_HSD_ID,
            requested_quantity_litres: Number(newIndentQty) || 10000,
            unit_price: 84.5,
            tax_amount: Math.round((Number(newIndentQty) || 10000) * 1.5),
          },
        ],
      });
      setActionMsg("New supply indent submitted.");
      await fetchAll();
    } catch (err: any) {
      setActionMsg(`Error: ${err.detail || err.message}`);
    } finally {
      setCreatingIndent(false);
    }
  };

  const handleCalculatePrice = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!accessToken) return;
    try {
      const res = await api.pricing.calculate(accessToken, {
        product_id: DEMO_HSD_ID,
        location_node_id: DEMO_DEPOT_ID,
        jurisdiction_code: "IN-MH",
        quantity_litres: Number(calcQty) || 1000,
      });
      setCalcResult(res);
    } catch (err: any) {
      setActionMsg(`Pricing error: ${err.detail || err.message}`);
    }
  };

  if (loading) return <LoadingState message="Loading distribution network…" />;
  if (error) return <ErrorState message={error} />;

  const totalBg = guarantees.reduce((sum, g) => sum + Number(g.amount), 0);

  return (
    <div className="flex flex-col gap-6">
      {/* KPI Overview */}
      <section className="grid grid-cols-2 gap-4 sm:grid-cols-4">
        <StatCard label="Active Agreements" value={agreements.length} />
        <StatCard label="Supply Indents" value={indents.length} />
        <StatCard
          label="Party Balance (₹)"
          value={Number(runningBalance).toLocaleString("en-IN", { maximumFractionDigits: 2 })}
        />
        <StatCard
          label="Bank Guarantee (₹)"
          value={totalBg.toLocaleString("en-IN", { maximumFractionDigits: 0 })}
        />
      </section>

      {actionMsg && (
        <div className="flex items-center justify-between rounded-lg border border-blue-200 bg-blue-50 px-4 py-2 text-sm text-blue-800">
          <span>{actionMsg}</span>
          <button onClick={() => setActionMsg(null)} className="text-xs font-semibold underline">
            Dismiss
          </button>
        </div>
      )}

      {/* Navigation Tabs */}
      <div className="flex gap-2 border-b border-slate-200">
        {(
          [
            { key: "overview", label: "Agreements & Credit" },
            { key: "indents", label: `Supply Indents (${indents.length})` },
            { key: "pricing", label: "Pricing & Tax Engine" },
            { key: "ledger", label: `Party Ledger & Invoices (${invoices.length})` },
          ] as { key: TabKey; label: string }[]
        ).map((tab) => (
          <button
            key={tab.key}
            onClick={() => setActiveTab(tab.key)}
            className={`border-b-2 px-4 py-2 text-sm font-medium transition-colors ${
              activeTab === tab.key
                ? "border-blue-600 text-blue-600"
                : "border-transparent text-slate-500 hover:text-slate-700"
            }`}
          >
            {tab.label}
          </button>
        ))}
      </div>

      {/* Tab 1: Agreements & Credit */}
      {activeTab === "overview" && (
        <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
          <Card className="p-5">
            <h3 className="mb-3 text-base font-semibold text-slate-900">Partner Agreements</h3>
            <div className="flex flex-col gap-3">
              {agreements.map((agr) => (
                <div key={agr.id} className="rounded-lg border border-slate-200 p-3">
                  <div className="flex items-center justify-between">
                    <span className="font-mono text-sm font-semibold text-slate-900">
                      {agr.agreement_number}
                    </span>
                    <Badge variant={agr.status === "ACTIVE" ? "success" : "default"}>
                      {agr.status}
                    </Badge>
                  </div>
                  <p className="mt-1 text-xs text-slate-500">
                    Type: {agr.agreement_type} • Valid: {agr.validity_start} to {agr.validity_end ?? "Open"}
                  </p>
                  {agr.terms_and_conditions && (
                    <p className="mt-2 text-xs text-slate-700">{agr.terms_and_conditions}</p>
                  )}
                </div>
              ))}
              {agreements.length === 0 && (
                <p className="text-sm text-slate-500">No partner agreements found.</p>
              )}
            </div>
          </Card>

          <div className="flex flex-col gap-6">
            <Card className="p-5">
              <h3 className="mb-3 text-base font-semibold text-slate-900">Partner Credit Profile</h3>
              {creditProfile ? (
                <div className="grid grid-cols-2 gap-3 text-sm">
                  <div>
                    <span className="text-xs text-slate-500">Base Credit Limit</span>
                    <p className="font-semibold text-slate-900">
                      ₹{Number(creditProfile.credit_limit).toLocaleString("en-IN")}
                    </p>
                  </div>
                  <div>
                    <span className="text-xs text-slate-500">Credit Window</span>
                    <p className="font-semibold text-slate-900">{creditProfile.credit_days} Days</p>
                  </div>
                  <div>
                    <span className="text-xs text-slate-500">Temp Enhancement</span>
                    <p className="font-semibold text-emerald-700">
                      +₹{Number(creditProfile.temporary_enhancement_limit ?? 0).toLocaleString("en-IN")}
                    </p>
                  </div>
                  <div>
                    <span className="text-xs text-slate-500">Status</span>
                    <div>
                      <Badge variant={creditProfile.is_blocked_overdue ? "danger" : "success"}>
                        {creditProfile.status}
                      </Badge>
                    </div>
                  </div>
                </div>
              ) : (
                <p className="text-sm text-slate-500">No credit profile configured.</p>
              )}
            </Card>

            <Card className="p-5">
              <h3 className="mb-3 text-base font-semibold text-slate-900">Bank Guarantees</h3>
              {guarantees.map((bg) => (
                <div key={bg.id} className="flex items-center justify-between border-b border-slate-100 py-2 last:border-0">
                  <div>
                    <p className="font-mono text-sm font-medium text-slate-900">{bg.bg_number}</p>
                    <p className="text-xs text-slate-500">{bg.issuing_bank} • Exp: {bg.expiry_date}</p>
                  </div>
                  <div className="text-right">
                    <p className="text-sm font-semibold text-slate-900">
                      ₹{Number(bg.amount).toLocaleString("en-IN")}
                    </p>
                    <Badge variant="success">{bg.status}</Badge>
                  </div>
                </div>
              ))}
            </Card>
          </div>
        </div>
      )}

      {/* Tab 2: Supply Indents */}
      {activeTab === "indents" && (
        <div className="flex flex-col gap-6">
          <Card className="p-4">
            <form onSubmit={handleCreateIndent} className="flex flex-wrap items-end gap-4">
              <div>
                <label className="block text-xs font-medium text-slate-600">
                  Quick Requisition (HSD - Litres)
                </label>
                <input
                  type="number"
                  min={1000}
                  step={1000}
                  value={newIndentQty}
                  onChange={(e) => setNewIndentQty(e.target.value)}
                  className="mt-1 rounded-md border border-slate-300 px-3 py-1.5 text-sm"
                />
              </div>
              <button
                type="submit"
                disabled={creatingIndent}
                className="rounded-md bg-blue-600 px-4 py-2 text-sm font-medium text-white hover:bg-blue-700 disabled:opacity-50"
              >
                {creatingIndent ? "Submitting…" : "Raise Supply Indent"}
              </button>
            </form>
          </Card>

          <Card className="overflow-hidden">
            <div className="overflow-x-auto">
              <table className="w-full text-left text-sm">
                <thead className="border-b border-slate-200 bg-slate-50 text-xs font-semibold uppercase text-slate-500">
                  <tr>
                    <th className="px-4 py-3">Indent #</th>
                    <th className="px-4 py-3">Delivery Date</th>
                    <th className="px-4 py-3">Volume (L)</th>
                    <th className="px-4 py-3">Estimated (₹)</th>
                    <th className="px-4 py-3">Status</th>
                    <th className="px-4 py-3">Workflow Action</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {indents.map((ind) => {
                    const nextAction = NEXT_INDENT_STATUS[ind.status];
                    return (
                      <tr key={ind.id} className="hover:bg-slate-50">
                        <td className="px-4 py-3 font-mono text-xs font-semibold text-slate-900">
                          {ind.indent_number}
                        </td>
                        <td className="px-4 py-3 text-slate-600">{ind.requested_delivery_date}</td>
                        <td className="px-4 py-3 font-medium">
                          {Number(ind.total_volume_litres).toLocaleString("en-IN")} L
                        </td>
                        <td className="px-4 py-3 font-medium">
                          ₹{Number(ind.estimated_amount).toLocaleString("en-IN")}
                        </td>
                        <td className="px-4 py-3">
                          <Badge
                            variant={
                              ind.status === "DISPATCH_ORDER" || ind.status === "INVOICED"
                                ? "success"
                                : ind.status === "CANCELLED"
                                  ? "danger"
                                  : "default"
                            }
                          >
                            {ind.status}
                          </Badge>
                        </td>
                        <td className="px-4 py-3">
                          {nextAction ? (
                            <button
                              onClick={() => handleTransitionIndent(ind.id, nextAction.next)}
                              className="rounded bg-slate-900 px-2.5 py-1 text-xs font-medium text-white hover:bg-slate-700"
                            >
                              {nextAction.label} →
                            </button>
                          ) : (
                            <span className="text-xs text-slate-400">Ready for Logistics</span>
                          )}
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          </Card>
        </div>
      )}

      {/* Tab 3: Pricing & Tax Engine */}
      {activeTab === "pricing" && (
        <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
          <Card className="p-5">
            <h3 className="mb-3 text-base font-semibold text-slate-900">Price Build-Ups</h3>
            <div className="flex flex-col gap-3">
              {buildups.map((pb) => (
                <div key={pb.id} className="rounded-lg border border-slate-200 p-3 text-sm">
                  <div className="flex justify-between font-medium text-slate-900">
                    <span>Base Refinery: ₹{Number(pb.base_rate_per_litre).toFixed(2)}/L</span>
                    <Badge variant="success">{pb.status}</Badge>
                  </div>
                  <p className="mt-1 text-xs text-slate-500">
                    Freight: ₹{Number(pb.freight_rate_per_litre).toFixed(2)}/L • Margin: ₹
                    {Number(pb.dealer_margin_per_litre).toFixed(2)}/L
                  </p>
                </div>
              ))}
            </div>

            <h3 className="mb-3 mt-6 text-base font-semibold text-slate-900">Statutory Tax Rules</h3>
            <div className="flex flex-col gap-2">
              {taxRules.map((tr) => (
                <div key={tr.id} className="flex items-center justify-between border-b border-slate-100 py-2 text-sm">
                  <div>
                    <span className="font-semibold text-slate-800">{tr.tax_type}</span>
                    <span className="ml-2 text-xs text-slate-500">({tr.jurisdiction_code})</span>
                  </div>
                  <span className="font-mono text-xs font-medium">
                    {tr.rate_type === "PERCENTAGE" ? `${Number(tr.rate_value)}%` : `₹${Number(tr.rate_value)}/L`}
                  </span>
                </div>
              ))}
            </div>
          </Card>

          <Card className="p-5">
            <h3 className="mb-3 text-base font-semibold text-slate-900">Order Pricing Calculator (HSD • IN-MH)</h3>
            <form onSubmit={handleCalculatePrice} className="flex items-end gap-3">
              <div className="flex-1">
                <label className="block text-xs font-medium text-slate-600">Quantity (Litres)</label>
                <input
                  type="number"
                  value={calcQty}
                  onChange={(e) => setCalcQty(e.target.value)}
                  className="mt-1 w-full rounded-md border border-slate-300 px-3 py-1.5 text-sm"
                />
              </div>
              <button
                type="submit"
                className="rounded-md bg-blue-600 px-4 py-2 text-sm font-medium text-white hover:bg-blue-700"
              >
                Calculate
              </button>
            </form>

            {calcResult && (
              <div className="mt-4 rounded-lg bg-slate-50 p-4 text-sm">
                <div className="flex justify-between py-1">
                  <span className="text-slate-600">Unit Base Rate</span>
                  <span className="font-mono font-medium">₹{Number(calcResult.unit_base_rate).toFixed(2)}/L</span>
                </div>
                <div className="flex justify-between py-1">
                  <span className="text-slate-600">Base Amount</span>
                  <span className="font-mono">₹{Number(calcResult.base_total).toLocaleString("en-IN")}</span>
                </div>
                <div className="flex justify-between py-1">
                  <span className="text-slate-600">Total Statutory Taxes</span>
                  <span className="font-mono">₹{Number(calcResult.tax_total).toLocaleString("en-IN")}</span>
                </div>
                <div className="mt-2 flex justify-between border-t border-slate-200 pt-2 font-semibold text-slate-900">
                  <span>Gross Order Payable (₹{Number(calcResult.unit_gross_price).toFixed(2)}/L)</span>
                  <span className="font-mono text-blue-700">
                    ₹{Number(calcResult.gross_total).toLocaleString("en-IN")}
                  </span>
                </div>
              </div>
            )}
          </Card>
        </div>
      )}

      {/* Tab 4: Party Ledger & Invoices */}
      {activeTab === "ledger" && (
        <div className="flex flex-col gap-6">
          <Card className="overflow-hidden">
            <div className="border-b border-slate-200 px-4 py-3">
              <h3 className="text-sm font-semibold text-slate-900">Commercial Invoices</h3>
            </div>
            <div className="overflow-x-auto">
              <table className="w-full text-left text-sm">
                <thead className="border-b border-slate-200 bg-slate-50 text-xs font-semibold uppercase text-slate-500">
                  <tr>
                    <th className="px-4 py-2">Invoice #</th>
                    <th className="px-4 py-2">Invoice Date</th>
                    <th className="px-4 py-2">Due Date</th>
                    <th className="px-4 py-2">Total (₹)</th>
                    <th className="px-4 py-2">Paid (₹)</th>
                    <th className="px-4 py-2">Status</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {invoices.map((inv) => (
                    <tr key={inv.id}>
                      <td className="px-4 py-2 font-mono text-xs font-semibold">{inv.invoice_number}</td>
                      <td className="px-4 py-2 text-slate-600">{inv.invoice_date}</td>
                      <td className="px-4 py-2 text-slate-600">{inv.due_date}</td>
                      <td className="px-4 py-2 font-medium">₹{Number(inv.total_amount).toLocaleString("en-IN")}</td>
                      <td className="px-4 py-2 text-emerald-700">₹{Number(inv.paid_amount).toLocaleString("en-IN")}</td>
                      <td className="px-4 py-2">
                        <Badge variant={inv.status === "PAID" ? "success" : "warning"}>{inv.status}</Badge>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </Card>

          <Card className="overflow-hidden">
            <div className="flex items-center justify-between border-b border-slate-200 px-4 py-3">
              <h3 className="text-sm font-semibold text-slate-900">Append-Only Party Ledger</h3>
              <span className="text-xs text-slate-500">Immutable PostgreSQL Trigger Enforced</span>
            </div>
            <div className="overflow-x-auto">
              <table className="w-full text-left text-sm">
                <thead className="border-b border-slate-200 bg-slate-50 text-xs font-semibold uppercase text-slate-500">
                  <tr>
                    <th className="px-4 py-2">Date</th>
                    <th className="px-4 py-2">Type</th>
                    <th className="px-4 py-2">Document #</th>
                    <th className="px-4 py-2">Debit (₹)</th>
                    <th className="px-4 py-2">Credit (₹)</th>
                    <th className="px-4 py-2">Running Balance (₹)</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {ledger.map((entry) => (
                    <tr key={entry.id}>
                      <td className="px-4 py-2 text-slate-600">{entry.entry_date}</td>
                      <td className="px-4 py-2">
                        <Badge variant="default">{entry.entry_type}</Badge>
                      </td>
                      <td className="px-4 py-2 font-mono text-xs">{entry.document_number}</td>
                      <td className="px-4 py-2 text-red-700">
                        {Number(entry.debit_amount) > 0 ? `₹${Number(entry.debit_amount).toLocaleString("en-IN")}` : "—"}
                      </td>
                      <td className="px-4 py-2 text-emerald-700">
                        {Number(entry.credit_amount) > 0 ? `₹${Number(entry.credit_amount).toLocaleString("en-IN")}` : "—"}
                      </td>
                      <td className="px-4 py-2 font-mono font-semibold">
                        ₹{Number(entry.running_balance).toLocaleString("en-IN")}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </Card>
        </div>
      )}
    </div>
  );
}
