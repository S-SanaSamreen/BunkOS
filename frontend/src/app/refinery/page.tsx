"use client";

import { useEffect, useState, useCallback } from "react";
import { ProtectedRoute } from "@/components/layout/ProtectedRoute";
import { WorkspaceShell } from "@/components/layout/WorkspaceShell";
import { StatCard, Card, Badge, LoadingState, ErrorState } from "@/components/ui";
import { api, CrudeCargoResponse, RefineryRunResponse, ProductBatchResponse, TradeDealResponse } from "@/lib/api";
import { useAuth } from "@/contexts/AuthContext";

type TabKey = "cargoes" | "runs" | "batches" | "deals";

export default function RefineryPage() {
  return (
    <ProtectedRoute workspace="refinery">
      <WorkspaceShell title="Refinery & Trade Operations">
        <RefineryDashboard />
      </WorkspaceShell>
    </ProtectedRoute>
  );
}

function RefineryDashboard() {
  const { accessToken, isAuthenticated, hasPermission } = useAuth();
  const canManage = hasPermission("refinery:manage");

  const [activeTab, setActiveTab] = useState<TabKey>("cargoes");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [actionMsg, setActionMsg] = useState<string | null>(null);

  const [cargoes, setCargoes] = useState<CrudeCargoResponse[]>([]);
  const [runs, setRuns] = useState<RefineryRunResponse[]>([]);
  const [batches, setBatches] = useState<ProductBatchResponse[]>([]);
  const [deals, setDeals] = useState<TradeDealResponse[]>([]);

  // Cargo form
  const [cargoNum, setCargoNum] = useState("CRG-2026-001");
  const [crudeGrade, setCrudeGrade] = useState("Arabian Light");
  const [vesselName, setVesselName] = useState("MT Sunrise");
  const [blQty, setBlQty] = useState("100000");

  // Run form
  const [runNum, setRunNum] = useState("RUN-2026-001");
  const [runGrade, setRunGrade] = useState("Arabian Light");
  const [crudeCharged, setCrudeCharged] = useState("50000");

  // Batch form
  const [batchNum, setBatchNum] = useState("BATCH-2026-001");
  const [batchQty, setBatchQty] = useState("22000");

  // Deal form
  const [dealNum, setDealNum] = useState("DEAL-2026-001");
  const [dealType, setDealType] = useState("PURCHASE");
  const [counterparty, setCounterparty] = useState("Saudi Aramco Trading");
  const [dealQty, setDealQty] = useState("100000");

  const refreshData = useCallback(async () => {
    if (!accessToken) return;
    try {
      setLoading(true);
      setError(null);
      const [c, r, b, d] = await Promise.all([
        api.refinery.listCargoes(accessToken),
        api.refinery.listRuns(accessToken),
        api.refinery.listBatches(accessToken),
        api.refinery.listDeals(accessToken),
      ]);
      setCargoes(c);
      setRuns(r);
      setBatches(b);
      setDeals(d);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to load refinery data");
    } finally {
      setLoading(false);
    }
  }, [accessToken]);

  useEffect(() => {
    if (isAuthenticated) refreshData();
  }, [isAuthenticated, refreshData]);

  const handleCreateCargo = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!accessToken) return;
    try {
      setActionMsg(null);
      await api.refinery.createCargo(accessToken, {
        cargo_number: cargoNum,
        crude_grade: crudeGrade,
        vessel_name: vesselName,
        bl_quantity_mt: parseFloat(blQty),
      });
      setActionMsg(`✓ Cargo ${cargoNum} registered.`);
      setCargoNum(`CRG-${Math.floor(1000 + Math.random() * 9000)}`);
      await refreshData();
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to create cargo");
    }
  };

  const handleCreateRun = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!accessToken) return;
    try {
      setActionMsg(null);
      await api.refinery.createRun(accessToken, {
        run_number: runNum,
        crude_grade: runGrade,
        crude_charged_mt: parseFloat(crudeCharged),
        run_start: new Date().toISOString(),
      });
      setActionMsg(`✓ Refinery run ${runNum} started.`);
      setRunNum(`RUN-${Math.floor(1000 + Math.random() * 9000)}`);
      await refreshData();
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to create run");
    }
  };

  const handleCreateDeal = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!accessToken) return;
    try {
      setActionMsg(null);
      await api.refinery.createDeal(accessToken, {
        deal_number: dealNum,
        deal_type: dealType as "PURCHASE" | "SALE",
        counterparty_name: counterparty,
        product_id: "d0000000-0000-0000-0000-000000000001",
        quantity_mt: parseFloat(dealQty),
        currency: "USD",
      });
      setActionMsg(`✓ Trade deal ${dealNum} created.`);
      setDealNum(`DEAL-${Math.floor(1000 + Math.random() * 9000)}`);
      await refreshData();
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to create deal");
    }
  };

  if (loading && cargoes.length === 0) {
    return <LoadingState message="Loading refinery & trade data..." />;
  }

  const approvedBatches = batches.filter((b) => b.quality_status === "APPROVED").length;
  const heldBatches = batches.filter((b) => b.quality_status === "ON_HOLD" || b.quality_status === "REJECTED").length;
  const activeRuns = runs.filter((r) => r.status === "IN_PROGRESS").length;
  const openDeals = deals.filter((d) => d.status === "OPEN" || d.status === "CONFIRMED").length;

  const tabs: { key: TabKey; label: string }[] = [
    { key: "cargoes", label: "Crude Cargoes" },
    { key: "runs", label: "Refinery Runs" },
    { key: "batches", label: "Product Batches" },
    { key: "deals", label: "Trade Deals" },
  ];

  return (
    <div className="space-y-6">
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <StatCard label="Crude Cargoes" value={cargoes.length} unit="records" />
        <StatCard label="Active Runs" value={activeRuns} unit="in progress" trend="neutral" />
        <StatCard label="Approved Batches" value={approvedBatches} unit="released" trend="up" />
        <StatCard label="Batches On Hold" value={heldBatches} unit="blocked" trend={heldBatches > 0 ? "down" : "neutral"} />
      </div>

      {actionMsg && (
        <div className="rounded-md bg-emerald-500/10 border border-emerald-500/20 p-4 text-emerald-400 text-sm">
          {actionMsg}
        </div>
      )}
      {error && <ErrorState message={error} />}

      <div className="border-b border-slate-800">
        <nav className="-mb-px flex space-x-8" aria-label="Tabs">
          {tabs.map((tab) => (
            <button
              key={tab.key}
              onClick={() => setActiveTab(tab.key)}
              className={`whitespace-nowrap py-4 px-1 border-b-2 font-medium text-sm transition-colors ${
                activeTab === tab.key
                  ? "border-emerald-500 text-emerald-400"
                  : "border-transparent text-slate-400 hover:text-slate-200 hover:border-slate-700"
              }`}
            >
              {tab.label}
            </button>
          ))}
        </nav>
      </div>

      {activeTab === "cargoes" && (
        <div className="space-y-6">
          {canManage && (
            <Card className="space-y-4">
              <h3 className="text-base font-semibold text-slate-800">Register Crude Cargo</h3>
              <form onSubmit={handleCreateCargo} className="grid grid-cols-1 sm:grid-cols-4 gap-4">
                {[
                  { label: "Cargo Number", value: cargoNum, set: setCargoNum },
                  { label: "Crude Grade", value: crudeGrade, set: setCrudeGrade },
                  { label: "Vessel Name", value: vesselName, set: setVesselName },
                  { label: "B/L Quantity (MT)", value: blQty, set: setBlQty, type: "number" },
                ].map(({ label, value, set, type }) => (
                  <div key={label}>
                    <label className="block text-xs font-medium text-slate-600 mb-1">{label}</label>
                    <input
                      type={type ?? "text"}
                      value={value}
                      onChange={(e) => set(e.target.value)}
                      required
                      className="w-full rounded bg-slate-50 border border-slate-300 px-3 py-1.5 text-sm text-slate-900 focus:outline-none focus:border-emerald-500"
                    />
                  </div>
                ))}
                <div className="sm:col-span-4 flex justify-end">
                  <button type="submit" className="rounded bg-emerald-600 px-4 py-2 text-sm font-medium text-white hover:bg-emerald-500">
                    Register Cargo
                  </button>
                </div>
              </form>
            </Card>
          )}
          <Card className="space-y-4">
            <h3 className="text-base font-semibold text-slate-800">Crude Cargo Registry</h3>
            <div className="overflow-x-auto">
              <table className="w-full text-left text-sm text-slate-700">
                <thead className="border-b border-slate-200 text-xs uppercase text-slate-500 bg-slate-50">
                  <tr>
                    <th className="py-3 px-4">Cargo No</th>
                    <th className="py-3 px-4">Grade</th>
                    <th className="py-3 px-4">Vessel</th>
                    <th className="py-3 px-4">B/L Qty (MT)</th>
                    <th className="py-3 px-4">Shore Received</th>
                    <th className="py-3 px-4">Outturn Loss</th>
                    <th className="py-3 px-4">Status</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {cargoes.map((c) => (
                    <tr key={c.id} className="hover:bg-slate-50">
                      <td className="py-3 px-4 font-mono text-emerald-600 font-semibold">{c.cargo_number}</td>
                      <td className="py-3 px-4">{c.crude_grade}</td>
                      <td className="py-3 px-4">{c.vessel_name ?? "—"}</td>
                      <td className="py-3 px-4 font-mono">{c.bl_quantity_mt ?? "—"}</td>
                      <td className="py-3 px-4 font-mono">{c.shore_received_mt ?? "—"}</td>
                      <td className="py-3 px-4 font-mono text-amber-600">{c.outturn_loss_mt ?? "—"}</td>
                      <td className="py-3 px-4">
                        <Badge variant={c.status === "DISCHARGED" || c.status === "CLOSED" ? "success" : c.status === "IN_TRANSIT" ? "warning" : "default"}>
                          {c.status}
                        </Badge>
                      </td>
                    </tr>
                  ))}
                  {cargoes.length === 0 && (
                    <tr><td colSpan={7} className="py-6 text-center text-slate-400">No cargoes registered.</td></tr>
                  )}
                </tbody>
              </table>
            </div>
          </Card>
        </div>
      )}

      {activeTab === "runs" && (
        <div className="space-y-6">
          {canManage && (
            <Card className="space-y-4">
              <h3 className="text-base font-semibold text-slate-800">Start Refinery Run</h3>
              <form onSubmit={handleCreateRun} className="grid grid-cols-1 sm:grid-cols-3 gap-4">
                {[
                  { label: "Run Number", value: runNum, set: setRunNum },
                  { label: "Crude Grade", value: runGrade, set: setRunGrade },
                  { label: "Crude Charged (MT)", value: crudeCharged, set: setCrudeCharged, type: "number" },
                ].map(({ label, value, set, type }) => (
                  <div key={label}>
                    <label className="block text-xs font-medium text-slate-600 mb-1">{label}</label>
                    <input
                      type={type ?? "text"}
                      value={value}
                      onChange={(e) => set(e.target.value)}
                      required
                      className="w-full rounded bg-slate-50 border border-slate-300 px-3 py-1.5 text-sm text-slate-900 focus:outline-none focus:border-emerald-500"
                    />
                  </div>
                ))}
                <div className="sm:col-span-3 flex justify-end">
                  <button type="submit" className="rounded bg-emerald-600 px-4 py-2 text-sm font-medium text-white hover:bg-emerald-500">
                    Start Run
                  </button>
                </div>
              </form>
            </Card>
          )}
          <Card className="space-y-4">
            <h3 className="text-base font-semibold text-slate-800">Refinery Runs & Mass Balance</h3>
            <div className="overflow-x-auto">
              <table className="w-full text-left text-sm text-slate-700">
                <thead className="border-b border-slate-200 text-xs uppercase text-slate-500 bg-slate-50">
                  <tr>
                    <th className="py-3 px-4">Run No</th>
                    <th className="py-3 px-4">Grade</th>
                    <th className="py-3 px-4">Crude In (MT)</th>
                    <th className="py-3 px-4">Diesel Yield</th>
                    <th className="py-3 px-4">Petrol Yield</th>
                    <th className="py-3 px-4">Mass Balance Var.</th>
                    <th className="py-3 px-4">Status</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {runs.map((r) => (
                    <tr key={r.id} className="hover:bg-slate-50">
                      <td className="py-3 px-4 font-mono text-emerald-600 font-semibold">{r.run_number}</td>
                      <td className="py-3 px-4">{r.crude_grade}</td>
                      <td className="py-3 px-4 font-mono">{r.crude_charged_mt}</td>
                      <td className="py-3 px-4 font-mono">{r.yield_diesel_mt ?? "—"}</td>
                      <td className="py-3 px-4 font-mono">{r.yield_petrol_mt ?? "—"}</td>
                      <td className="py-3 px-4 font-mono text-amber-600">{r.mass_balance_variance_mt ?? "—"}</td>
                      <td className="py-3 px-4">
                        <Badge variant={r.status === "COMPLETED" ? "success" : r.status === "IN_PROGRESS" ? "warning" : "default"}>
                          {r.status}
                        </Badge>
                      </td>
                    </tr>
                  ))}
                  {runs.length === 0 && (
                    <tr><td colSpan={7} className="py-6 text-center text-slate-400">No refinery runs recorded.</td></tr>
                  )}
                </tbody>
              </table>
            </div>
          </Card>
        </div>
      )}

      {activeTab === "batches" && (
        <Card className="space-y-4">
          <h3 className="text-base font-semibold text-slate-800">Product Batches — Quality Gate (BR-13)</h3>
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm text-slate-700">
              <thead className="border-b border-slate-200 text-xs uppercase text-slate-500 bg-slate-50">
                <tr>
                  <th className="py-3 px-4">Batch No</th>
                  <th className="py-3 px-4">Qty (MT)</th>
                  <th className="py-3 px-4">Qty (KL)</th>
                  <th className="py-3 px-4">Density</th>
                  <th className="py-3 px-4">Production Date</th>
                  <th className="py-3 px-4">Lab Summary</th>
                  <th className="py-3 px-4">Quality Status</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {batches.map((b) => (
                  <tr key={b.id} className={b.quality_status === "ON_HOLD" || b.quality_status === "REJECTED" ? "bg-rose-50" : "hover:bg-slate-50"}>
                    <td className="py-3 px-4 font-mono text-emerald-600 font-semibold">{b.batch_number}</td>
                    <td className="py-3 px-4 font-mono">{b.quantity_mt}</td>
                    <td className="py-3 px-4 font-mono">{b.quantity_kl ?? "—"}</td>
                    <td className="py-3 px-4">{b.density_at_15c ?? "—"}</td>
                    <td className="py-3 px-4">{b.production_date}</td>
                    <td className="py-3 px-4 text-xs text-slate-500 max-w-xs truncate">{b.lab_result_summary ?? "Pending lab"}</td>
                    <td className="py-3 px-4">
                      <Badge variant={b.quality_status === "APPROVED" ? "success" : b.quality_status === "PENDING" ? "default" : "danger"}>
                        {b.quality_status}
                      </Badge>
                    </td>
                  </tr>
                ))}
                {batches.length === 0 && (
                  <tr><td colSpan={7} className="py-6 text-center text-slate-400">No product batches recorded.</td></tr>
                )}
              </tbody>
            </table>
          </div>
        </Card>
      )}

      {activeTab === "deals" && (
        <div className="space-y-6">
          {canManage && (
            <Card className="space-y-4">
              <h3 className="text-base font-semibold text-slate-800">Create Trade Deal</h3>
              <form onSubmit={handleCreateDeal} className="grid grid-cols-1 sm:grid-cols-4 gap-4">
                <div>
                  <label className="block text-xs font-medium text-slate-600 mb-1">Deal Number</label>
                  <input type="text" value={dealNum} onChange={(e) => setDealNum(e.target.value)} required className="w-full rounded bg-slate-50 border border-slate-300 px-3 py-1.5 text-sm text-slate-900 focus:outline-none focus:border-emerald-500" />
                </div>
                <div>
                  <label className="block text-xs font-medium text-slate-600 mb-1">Type</label>
                  <select value={dealType} onChange={(e) => setDealType(e.target.value)} className="w-full rounded bg-slate-50 border border-slate-300 px-3 py-1.5 text-sm text-slate-900 focus:outline-none focus:border-emerald-500">
                    <option value="PURCHASE">PURCHASE</option>
                    <option value="SALE">SALE</option>
                  </select>
                </div>
                <div>
                  <label className="block text-xs font-medium text-slate-600 mb-1">Counterparty</label>
                  <input type="text" value={counterparty} onChange={(e) => setCounterparty(e.target.value)} required className="w-full rounded bg-slate-50 border border-slate-300 px-3 py-1.5 text-sm text-slate-900 focus:outline-none focus:border-emerald-500" />
                </div>
                <div>
                  <label className="block text-xs font-medium text-slate-600 mb-1">Quantity (MT)</label>
                  <input type="number" value={dealQty} onChange={(e) => setDealQty(e.target.value)} required className="w-full rounded bg-slate-50 border border-slate-300 px-3 py-1.5 text-sm text-slate-900 focus:outline-none focus:border-emerald-500" />
                </div>
                <div className="sm:col-span-4 flex justify-end">
                  <button type="submit" className="rounded bg-emerald-600 px-4 py-2 text-sm font-medium text-white hover:bg-emerald-500">
                    Create Deal
                  </button>
                </div>
              </form>
            </Card>
          )}
          <Card className="space-y-4">
            <h3 className="text-base font-semibold text-slate-800">Trade Deal Register</h3>
            <div className="overflow-x-auto">
              <table className="w-full text-left text-sm text-slate-700">
                <thead className="border-b border-slate-200 text-xs uppercase text-slate-500 bg-slate-50">
                  <tr>
                    <th className="py-3 px-4">Deal No</th>
                    <th className="py-3 px-4">Type</th>
                    <th className="py-3 px-4">Counterparty</th>
                    <th className="py-3 px-4">Qty (MT)</th>
                    <th className="py-3 px-4">Price Basis</th>
                    <th className="py-3 px-4">Incoterms</th>
                    <th className="py-3 px-4">Status</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {deals.map((d) => (
                    <tr key={d.id} className="hover:bg-slate-50">
                      <td className="py-3 px-4 font-mono text-emerald-600 font-semibold">{d.deal_number}</td>
                      <td className="py-3 px-4"><Badge variant={d.deal_type === "PURCHASE" ? "info" : "success"}>{d.deal_type}</Badge></td>
                      <td className="py-3 px-4">{d.counterparty_name}</td>
                      <td className="py-3 px-4 font-mono">{d.quantity_mt}</td>
                      <td className="py-3 px-4">{d.price_basis ?? "—"}</td>
                      <td className="py-3 px-4">{d.incoterms ?? "—"}</td>
                      <td className="py-3 px-4">
                        <Badge variant={d.status === "EXECUTED" ? "success" : d.status === "CONFIRMED" ? "warning" : d.status === "CANCELLED" ? "danger" : "default"}>
                          {d.status}
                        </Badge>
                      </td>
                    </tr>
                  ))}
                  {deals.length === 0 && (
                    <tr><td colSpan={7} className="py-6 text-center text-slate-400">No trade deals recorded.</td></tr>
                  )}
                </tbody>
              </table>
            </div>
          </Card>
        </div>
      )}
    </div>
  );
}
