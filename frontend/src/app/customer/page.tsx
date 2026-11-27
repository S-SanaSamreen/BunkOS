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
  B2BAccountResponse,
  FleetVehicleResponse,
  FuelCardResponse,
  BulkSupplyContractResponse,
  FleetDispenseAuthResponse,
  B2BLedgerEntryResponse,
} from "@/lib/api";
import { useAuth } from "@/contexts/AuthContext";

const DEMO_STATION_ID = "b0000000-0000-0000-0000-000000000001";
const DEMO_HSD_ID = "d0000000-0000-0000-0000-000000000001";

type TabKey = "fleet" | "dispense" | "contracts" | "ledger";

export default function CustomerPage() {
  return (
    <ProtectedRoute workspace="customer">
      <WorkspaceShell title="Customer & Fleet Portal">
        <CustomerDashboard />
      </WorkspaceShell>
    </ProtectedRoute>
  );
}

function CustomerDashboard() {
  const { accessToken, isAuthenticated, hasPermission } = useAuth();
  const canPortal = hasPermission("customer:portal");
  const [activeTab, setActiveTab] = useState<TabKey>("fleet");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [actionMsg, setActionMsg] = useState<string | null>(null);

  const [accounts, setAccounts] = useState<B2BAccountResponse[]>([]);
  const [vehicles, setVehicles] = useState<FleetVehicleResponse[]>([]);
  const [cards, setCards] = useState<FuelCardResponse[]>([]);
  const [contracts, setContracts] = useState<BulkSupplyContractResponse[]>([]);
  const [auths, setAuths] = useState<FleetDispenseAuthResponse[]>([]);
  const [ledger, setLedger] = useState<B2BLedgerEntryResponse[]>([]);

  // Register vehicle form
  const [vehReg, setVehReg] = useState("MH12XY7700");
  const [vehLimit, setVehLimit] = useState("5000");

  // Authorize dispense form
  const [dispVehicleId, setDispVehicleId] = useState("");
  const [dispCardId, setDispCardId] = useState("");
  const [dispQty, setDispQty] = useState("250");
  const [dispRate, setDispRate] = useState("87.50");

  // Payment form
  const [payAmt, setPayAmt] = useState("20000");
  const [payRef, setPayRef] = useState("UPI-CORP-9001");

  const fetchAll = useCallback(async () => {
    if (!accessToken) {
      setLoading(false);
      return;
    }
    try {
      const [acctRes, vehRes, cardRes, ctrRes, authRes] = await Promise.all([
        api.commercialOps.listAccounts(accessToken),
        api.commercialOps.listVehicles(accessToken),
        api.commercialOps.listCards(accessToken),
        api.commercialOps.listContracts(accessToken),
        api.commercialOps.listAuthorizations(accessToken),
      ]);
      setAccounts(acctRes);
      setVehicles(vehRes);
      setCards(cardRes);
      setContracts(ctrRes);
      setAuths(authRes);

      if (acctRes.length > 0) {
        const ledRes = await api.commercialOps.getLedger(accessToken, acctRes[0].id);
        setLedger(ledRes);
      }
      if (vehRes.length > 0 && !dispVehicleId) setDispVehicleId(vehRes[0].id);
      if (cardRes.length > 0 && !dispCardId) setDispCardId(cardRes[0].id);
      setError(null);
    } catch (err: any) {
      setError(err.detail || err.message || "Failed to load commercial fleet portal.");
    } finally {
      setLoading(false);
    }
  }, [accessToken, dispVehicleId, dispCardId]);

  useEffect(() => {
    if (isAuthenticated && accessToken) {
      setLoading(true);
      fetchAll();
    }
  }, [isAuthenticated, accessToken, fetchAll]);

  const primaryAccount = accounts[0];

  const handleRegisterVehicle = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!accessToken || !primaryAccount) return;
    try {
      await api.commercialOps.registerVehicle(accessToken, {
        account_id: primaryAccount.id,
        registration_number: vehReg,
        vehicle_type: "HEAVY_TRUCK",
        monthly_limit_litres: Number(vehLimit) || 5000,
      });
      setActionMsg(`Vehicle ${vehReg} registered.`);
      await fetchAll();
    } catch (err: any) {
      setActionMsg(`Error: ${err.detail || err.message}`);
    }
  };

  const handleToggleCard = async (card: FuelCardResponse) => {
    if (!accessToken) return;
    const next = card.status === "ACTIVE" ? "BLOCKED" : "ACTIVE";
    try {
      await api.commercialOps.updateCardStatus(accessToken, card.id, next);
      setActionMsg(`Card ${card.card_number} is now ${next}.`);
      await fetchAll();
    } catch (err: any) {
      setActionMsg(`Error: ${err.detail || err.message}`);
    }
  };

  const handleAuthorizeDispense = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!accessToken || !primaryAccount) return;
    try {
      const activeProductId = contracts[0]?.product_id || DEMO_HSD_ID;
      const auth = await api.commercialOps.authorizeDispense(accessToken, {
        account_id: primaryAccount.id,
        node_id: DEMO_STATION_ID,
        product_id: activeProductId,
        quantity_litres: Number(dispQty) || 100,
        unit_price: Number(dispRate) || 87.5,
        vehicle_id: dispVehicleId || undefined,
        card_id: dispCardId || undefined,
      });
      setActionMsg(`Authorized & captured ${auth.auth_code} for ₹${Number(auth.total_amount).toLocaleString("en-IN")}.`);
      await fetchAll();
    } catch (err: any) {
      setActionMsg(`Declined: ${err.detail || err.message}`);
    }
  };

  const handleRecordPayment = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!accessToken || !primaryAccount) return;
    try {
      await api.commercialOps.recordPayment(accessToken, {
        account_id: primaryAccount.id,
        amount: Number(payAmt) || 10000,
        reference_number: payRef,
      });
      setActionMsg(`Payment ${payRef} credited to B2B ledger.`);
      await fetchAll();
    } catch (err: any) {
      setActionMsg(`Error: ${err.detail || err.message}`);
    }
  };

  if (loading) return <LoadingState message="Loading B2B fleet portal…" />;
  if (error) return <ErrorState message={error} />;

  return (
    <div className="flex flex-col gap-6">
      {primaryAccount && (
        <Card className="p-4">
          <div className="flex items-center justify-between">
            <div>
              <h3 className="font-semibold text-slate-900">{primaryAccount.company_name}</h3>
              <p className="text-xs text-slate-500">
                Account: {primaryAccount.account_code} • GSTIN: {primaryAccount.tax_id ?? "N/A"} • Cycle: {primaryAccount.billing_cycle_days} Days
              </p>
            </div>
            <Badge variant="success">{primaryAccount.status}</Badge>
          </div>
        </Card>
      )}

      {!canPortal && (
        <div className="rounded-lg border border-amber-200 bg-amber-50 px-4 py-2 text-xs text-amber-800">
          Read-Only Fleet Auditor View — Fleet mutations require <code className="font-mono">customer:portal</code>.
        </div>
      )}
      <section className="grid grid-cols-2 gap-4 sm:grid-cols-4">
        <StatCard label="B2B Accounts" value={accounts.length} />
        <StatCard label="Fleet Vehicles" value={vehicles.length} />
        <StatCard
          label="Outstanding (₹)"
          value={Number(primaryAccount?.current_balance ?? 0).toLocaleString("en-IN")}
        />
        <StatCard label="Dispenses" value={auths.length} />
      </section>

      {actionMsg && (
        <div className="flex items-center justify-between rounded-lg border border-blue-200 bg-blue-50 px-4 py-2 text-sm text-blue-800">
          <span>{actionMsg}</span>
          <button onClick={() => setActionMsg(null)} className="text-xs font-semibold underline">
            Dismiss
          </button>
        </div>
      )}

      <div className="flex gap-2 border-b border-slate-200">
        {(
          [
            { key: "fleet", label: `Vehicles & Fuel Cards (${vehicles.length})` },
            { key: "dispense", label: `Fleet Authorizations (${auths.length})` },
            { key: "contracts", label: `Bulk Contracts (${contracts.length})` },
            { key: "ledger", label: "B2B Ledger & Settlement" },
          ] as { key: TabKey; label: string }[]
        ).map((t) => (
          <button
            key={t.key}
            onClick={() => setActiveTab(t.key)}
            className={`border-b-2 px-4 py-2 text-sm font-medium transition-colors ${
              activeTab === t.key
                ? "border-blue-600 text-blue-600"
                : "border-transparent text-slate-500 hover:text-slate-700"
            }`}
          >
            {t.label}
          </button>
        ))}
      </div>

      {/* Tab 1: Vehicles & Cards */}
      {activeTab === "fleet" && (
        <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
          <Card className="p-5">
            <h3 className="mb-3 text-base font-semibold text-slate-900">Fleet Vehicles</h3>
            {canPortal && (
              <form onSubmit={handleRegisterVehicle} className="mb-4 flex flex-wrap items-end gap-2 border-b border-slate-100 pb-4">
                <div>
                  <label className="block text-xs font-medium text-slate-600">Reg #</label>
                  <input
                    type="text"
                    required
                    value={vehReg}
                    onChange={(e) => setVehReg(e.target.value)}
                    className="mt-1 w-32 rounded border border-slate-300 px-2 py-1 text-xs font-mono"
                  />
                </div>
                <div>
                  <label className="block text-xs font-medium text-slate-600">Monthly Cap (L)</label>
                  <input
                    type="number"
                    required
                    value={vehLimit}
                    onChange={(e) => setVehLimit(e.target.value)}
                    className="mt-1 w-24 rounded border border-slate-300 px-2 py-1 text-xs"
                  />
                </div>
                <button
                  type="submit"
                  className="rounded bg-blue-600 px-3 py-1.5 text-xs font-medium text-white hover:bg-blue-700"
                >
                  + Add Vehicle
                </button>
              </form>
            )}
            {vehicles.map((v) => (
              <div key={v.id} className="flex items-center justify-between border-b border-slate-100 py-2 text-sm last:border-0">
                <div>
                  <p className="font-mono font-semibold text-slate-900">{v.registration_number}</p>
                  <p className="text-xs text-slate-500">
                    {v.vehicle_type} • Cap: {Number(v.monthly_limit_litres).toLocaleString("en-IN")} L/mo
                  </p>
                </div>
                <Badge variant={v.status === "ACTIVE" ? "success" : "danger"}>{v.status}</Badge>
              </div>
            ))}
          </Card>

          <Card className="p-5">
            <h3 className="mb-3 text-base font-semibold text-slate-900">Fleet Fuel Cards</h3>
            {cards.map((c) => (
              <div key={c.id} className="flex items-center justify-between border-b border-slate-100 py-2.5 text-sm last:border-0">
                <div>
                  <p className="font-mono font-semibold text-slate-900">{c.card_number}</p>
                  <p className="text-xs text-slate-500">
                    Daily Limit: ₹{Number(c.daily_limit_amount).toLocaleString("en-IN")}
                  </p>
                </div>
                  <div className="flex items-center gap-2">
                  <Badge variant={c.status === "ACTIVE" ? "success" : "danger"}>{c.status}</Badge>
                  {canPortal && (
                    <button
                      onClick={() => handleToggleCard(c)}
                      className="rounded bg-slate-900 px-2 py-1 text-xs font-medium text-white hover:bg-slate-700"
                    >
                      {c.status === "ACTIVE" ? "Block" : "Unblock"}
                    </button>
                  )}
                </div>
              </div>
            ))}
          </Card>
        </div>
      )}

      {/* Tab 2: Fleet Dispense Authorizations */}
      {activeTab === "dispense" && (
        <div className="flex flex-col gap-6">
          <Card className="p-4">
            <h3 className="mb-3 text-sm font-semibold text-slate-900">Authorize Fleet Fueling (RO-001 • HSD)</h3>
            <form onSubmit={handleAuthorizeDispense} className="flex flex-wrap items-end gap-3 text-sm">
              <div>
                <label className="block text-xs font-medium text-slate-600">Vehicle</label>
                <select
                  value={dispVehicleId}
                  onChange={(e) => setDispVehicleId(e.target.value)}
                  className="mt-1 rounded border border-slate-300 px-2.5 py-1.5 text-xs"
                >
                  {vehicles.map((v) => (
                    <option key={v.id} value={v.id}>{v.registration_number}</option>
                  ))}
                </select>
              </div>
              <div>
                <label className="block text-xs font-medium text-slate-600">Fuel Card</label>
                <select
                  value={dispCardId}
                  onChange={(e) => setDispCardId(e.target.value)}
                  className="mt-1 rounded border border-slate-300 px-2.5 py-1.5 text-xs"
                >
                  {cards.map((c) => (
                    <option key={c.id} value={c.id}>{c.card_number} ({c.status})</option>
                  ))}
                </select>
              </div>
              <div>
                <label className="block text-xs font-medium text-slate-600">Litres</label>
                <input
                  type="number"
                  min={1}
                  value={dispQty}
                  onChange={(e) => setDispQty(e.target.value)}
                  className="mt-1 w-24 rounded border border-slate-300 px-2.5 py-1.5 text-sm"
                />
              </div>
              <div>
                <label className="block text-xs font-medium text-slate-600">Rate (₹/L)</label>
                <input
                  type="number"
                  step="0.01"
                  value={dispRate}
                  onChange={(e) => setDispRate(e.target.value)}
                  className="mt-1 w-24 rounded border border-slate-300 px-2.5 py-1.5 text-sm"
                />
              </div>
              <button
                type="submit"
                className="rounded-md bg-blue-600 px-4 py-2 text-sm font-medium text-white hover:bg-blue-700"
              >
                Authorize & Capture
              </button>
            </form>
          </Card>

          <Card className="overflow-hidden">
            <table className="w-full text-left text-sm">
              <thead className="border-b border-slate-200 bg-slate-50 text-xs font-semibold uppercase text-slate-500">
                <tr>
                  <th className="px-4 py-2">Auth Code</th>
                  <th className="px-4 py-2">Volume (L)</th>
                  <th className="px-4 py-2">Rate (₹/L)</th>
                  <th className="px-4 py-2">Total (₹)</th>
                  <th className="px-4 py-2">Status</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {auths.map((a) => (
                  <tr key={a.id}>
                    <td className="px-4 py-2 font-mono text-xs font-semibold">{a.auth_code}</td>
                    <td className="px-4 py-2">{Number(a.quantity_litres).toLocaleString("en-IN")} L</td>
                    <td className="px-4 py-2">₹{Number(a.unit_price).toFixed(2)}</td>
                    <td className="px-4 py-2 font-medium">₹{Number(a.total_amount).toLocaleString("en-IN")}</td>
                    <td className="px-4 py-2"><Badge variant="success">{a.status}</Badge></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </Card>
        </div>
      )}

      {/* Tab 3: Bulk Supply Contracts */}
      {activeTab === "contracts" && (
        <Card className="overflow-hidden">
          <table className="w-full text-left text-sm">
            <thead className="border-b border-slate-200 bg-slate-50 text-xs font-semibold uppercase text-slate-500">
              <tr>
                <th className="px-4 py-3">Contract #</th>
                <th className="px-4 py-3">Committed Volume</th>
                <th className="px-4 py-3">Contracted Rate</th>
                <th className="px-4 py-3">Validity</th>
                <th className="px-4 py-3">Status</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {contracts.map((c) => (
                <tr key={c.id}>
                  <td className="px-4 py-3 font-mono text-xs font-semibold">{c.contract_number}</td>
                  <td className="px-4 py-3">{Number(c.committed_volume_kl).toLocaleString("en-IN")} KL</td>
                  <td className="px-4 py-3 font-medium">₹{Number(c.contracted_rate_per_litre).toFixed(2)}/L</td>
                  <td className="px-4 py-3 text-slate-600">{c.valid_from} to {c.valid_to ?? "Open"}</td>
                  <td className="px-4 py-3"><Badge variant="success">{c.status}</Badge></td>
                </tr>
              ))}
            </tbody>
          </table>
        </Card>
      )}

      {/* Tab 4: B2B Ledger & Settlement */}
      {activeTab === "ledger" && (
        <div className="flex flex-col gap-6">
          <Card className="p-4">
            <h3 className="mb-3 text-sm font-semibold text-slate-900">Record B2B Payment</h3>
            <form onSubmit={handleRecordPayment} className="flex flex-wrap items-end gap-3 text-sm">
              <div>
                <label className="block text-xs font-medium text-slate-600">Amount (₹)</label>
                <input
                  type="number"
                  min={1}
                  required
                  value={payAmt}
                  onChange={(e) => setPayAmt(e.target.value)}
                  className="mt-1 w-32 rounded border border-slate-300 px-2.5 py-1.5 text-sm"
                />
              </div>
              <div>
                <label className="block text-xs font-medium text-slate-600">Reference #</label>
                <input
                  type="text"
                  required
                  value={payRef}
                  onChange={(e) => setPayRef(e.target.value)}
                  className="mt-1 w-36 rounded border border-slate-300 px-2.5 py-1.5 font-mono text-xs"
                />
              </div>
              <button
                type="submit"
                className="rounded-md bg-emerald-600 px-4 py-2 text-sm font-medium text-white hover:bg-emerald-700"
              >
                + Record Payment
              </button>
            </form>
          </Card>

          <Card className="overflow-hidden">
            <table className="w-full text-left text-sm">
              <thead className="border-b border-slate-200 bg-slate-50 text-xs font-semibold uppercase text-slate-500">
                <tr>
                  <th className="px-4 py-2">Date</th>
                  <th className="px-4 py-2">Type</th>
                  <th className="px-4 py-2">Doc #</th>
                  <th className="px-4 py-2">Debit (₹)</th>
                  <th className="px-4 py-2">Credit (₹)</th>
                  <th className="px-4 py-2">Balance (₹)</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {ledger.map((e) => (
                  <tr key={e.id}>
                    <td className="px-4 py-2 text-slate-600">{e.entry_date}</td>
                    <td className="px-4 py-2"><Badge variant="default">{e.entry_type}</Badge></td>
                    <td className="px-4 py-2 font-mono text-xs">{e.document_number}</td>
                    <td className="px-4 py-2 text-red-700">
                      {Number(e.debit_amount) > 0 ? `₹${Number(e.debit_amount).toLocaleString("en-IN")}` : "—"}
                    </td>
                    <td className="px-4 py-2 text-emerald-700">
                      {Number(e.credit_amount) > 0 ? `₹${Number(e.credit_amount).toLocaleString("en-IN")}` : "—"}
                    </td>
                    <td className="px-4 py-2 font-mono font-semibold">
                      ₹{Number(e.running_balance).toLocaleString("en-IN")}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </Card>
        </div>
      )}
    </div>
  );
}
