"use client";

import { useEffect, useState, useCallback, useMemo } from "react";
import { ProtectedRoute } from "@/components/layout/ProtectedRoute";
import { WorkspaceShell } from "@/components/layout/WorkspaceShell";
import {
  StatCard,
  EmptyState,
  Card,
  Badge,
  LoadingState,
  ErrorState,
} from "@/components/ui";
import { api } from "@/lib/api";
import { useAuth } from "@/contexts/AuthContext";

type StationTab = "shifts" | "tanks" | "credit" | "maintenance" | "audits";

export default function StationPage() {
  const { user, isAuthenticated, accessToken, hasPermission, hasAnyPermission } = useAuth();
  const [nodeId] = useState<string>("b0000000-0000-0000-0000-000000000001");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [actionMsg, setActionMsg] = useState<string | null>(null);

  const canViewShifts = hasAnyPermission("shift:view", "station:shift:enter", "shift:open");
  const canOpenShift = hasPermission("shift:open");
  const canCloseShift = hasPermission("shift:submit");
  const canVerifyShift = hasPermission("shift:verify");

  const canViewTanks = hasAnyPermission("station:config:view", "station:config:manage", "station:receipt:view", "station:receipt:manage");
  const canViewReceipts = hasAnyPermission("station:receipt:view", "station:receipt:manage");
  const canViewCredit = hasAnyPermission("station:credit:view", "station:credit:manage");
  const canManageCredit = hasPermission("station:credit:manage");
  const canViewMaint = hasAnyPermission("station:maintenance:view", "station:maintenance:manage");
  const canManageMaint = hasPermission("station:maintenance:manage");
  const canViewCompliance = hasAnyPermission("station:compliance:view", "station:compliance:manage");
  const canViewAudits = hasAnyPermission("station:audit:view", "station:audit:conduct", "station:audit:manage");
  const canConductAudit = hasAnyPermission("station:audit:conduct", "station:audit:manage");

  const availableTabs = useMemo(() => {
    const tabs: { key: StationTab; label: string }[] = [];
    if (canViewShifts) tabs.push({ key: "shifts", label: "Shifts & Readings" });
    if (canViewTanks || canViewReceipts) tabs.push({ key: "tanks", label: "Tanks & Receipts" });
    if (canViewCredit) tabs.push({ key: "credit", label: "Local Credit" });
    if (canViewMaint || canViewCompliance) tabs.push({ key: "maintenance", label: "Maintenance & Compliance" });
    if (canViewAudits) tabs.push({ key: "audits", label: "Station Audits" });
    return tabs;
  }, [canViewShifts, canViewTanks, canViewReceipts, canViewCredit, canViewMaint, canViewCompliance, canViewAudits]);

  const [activeTab, setActiveTab] = useState<StationTab>("shifts");

  useEffect(() => {
    if (availableTabs.length > 0 && !availableTabs.some((t) => t.key === activeTab)) {
      setActiveTab(availableTabs[0].key);
    }
  }, [availableTabs, activeTab]);

  const [newShiftNum, setNewShiftNum] = useState("SHF-001");
  const [openingShift, setOpeningShift] = useState(false);

  const [shifts, setShifts] = useState<any[]>([]);
  const [tanks, setTanks] = useState<any[]>([]);
  const [receipts, setReceipts] = useState<any[]>([]);
  const [creditCustomers, setCreditCustomers] = useState<any[]>([]);
  const [maintRequests, setMaintRequests] = useState<any[]>([]);
  const [complianceItems, setComplianceItems] = useState<any[]>([]);
  const [audits, setAudits] = useState<any[]>([]);

  // Credit Customer form
  const [custName, setCustName] = useState("");
  const [custLimit, setCustLimit] = useState("100000");

  // Maintenance form
  const [maintNum, setMaintNum] = useState("MNT-2026-01");
  const [maintDesc, setMaintDesc] = useState("");

  // Audit form
  const [auditNum, setAuditNum] = useState("AUD-2026-01");

  const token = accessToken || "";

  const fetchStationData = useCallback(async () => {
    if (!token) {
      setLoading(false);
      return;
    }
    try {
      const tasks: Promise<void>[] = [];

      if (canViewShifts) {
        tasks.push(
          api.stationShifts.list(token, nodeId).then(setShifts).catch(() => setShifts([])),
        );
      }
      if (canViewTanks) {
        tasks.push(
          api.stationTanks.list(token, nodeId).then(setTanks).catch(() => setTanks([])),
        );
      }
      if (canViewReceipts) {
        tasks.push(
          api.stationReceipts.list(token, nodeId).then(setReceipts).catch(() => setReceipts([])),
        );
      }
      if (canViewCredit) {
        tasks.push(
          api.stationCredit.listCustomers(token, nodeId).then(setCreditCustomers).catch(() => setCreditCustomers([])),
        );
      }
      if (canViewMaint) {
        tasks.push(
          api.stationMaintenance.list(token, nodeId).then(setMaintRequests).catch(() => setMaintRequests([])),
        );
      }
      if (canViewCompliance) {
        tasks.push(
          api.stationCompliance.list(token, nodeId).then(setComplianceItems).catch(() => setComplianceItems([])),
        );
      }
      if (canViewAudits) {
        tasks.push(
          api.stationAudit.list(token, nodeId).then(setAudits).catch(() => setAudits([])),
        );
      }

      await Promise.all(tasks);
      setError(null);
    } catch (err: any) {
      setError(err.detail || err.message || "Failed to load station data.");
    } finally {
      setLoading(false);
    }
  }, [
    token, nodeId, canViewShifts, canViewTanks, canViewReceipts,
    canViewCredit, canViewMaint, canViewCompliance, canViewAudits,
  ]);

  useEffect(() => {
    if (isAuthenticated && token) {
      setLoading(true);
      fetchStationData();
    }
  }, [isAuthenticated, token, fetchStationData]);

  const handleOpenShift = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!token || !newShiftNum.trim()) return;
    setOpeningShift(true);
    try {
      await api.stationShifts.open(token, nodeId, { shift_number: newShiftNum.trim() });
      setActionMsg(`Shift ${newShiftNum.trim()} opened.`);
      setNewShiftNum(`SHF-${shifts.length + 2}`);
      await fetchStationData();
    } catch (err: any) {
      setActionMsg(`Error: ${err.detail || err.message}`);
    } finally {
      setOpeningShift(false);
    }
  };

  const handleCloseShift = async (shiftId: string, shiftNumber: string) => {
    if (!token) return;
    try {
      await api.stationShifts.close(token, nodeId, shiftId, {
        actual_cash: 0,
        payment_breakdown: [{ payment_method: "CASH", amount: 0 }],
      });
      setActionMsg(`Shift ${shiftNumber} closed.`);
      await fetchStationData();
    } catch (err: any) {
      setActionMsg(`Error closing shift: ${err.detail || err.message}`);
    }
  };

  const handleVerifyShift = async (shiftId: string, shiftNumber: string) => {
    if (!token) return;
    try {
      await api.stationShifts.verify(token, nodeId, shiftId);
      setActionMsg(`Shift ${shiftNumber} verified.`);
      await fetchStationData();
    } catch (err: any) {
      setActionMsg(`Error verifying shift: ${err.detail || err.message}`);
    }
  };

  const handleCreateCreditCustomer = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!token || !custName.trim()) return;
    try {
      await api.stationCredit.createCustomer(token, nodeId, {
        name: custName.trim(),
        account_code: `CC-${Date.now()}`,
        credit_limit: Number(custLimit) || 50000,
      });
      setActionMsg(`Credit customer "${custName.trim()}" added.`);
      setCustName("");
      await fetchStationData();
    } catch (err: any) {
      setActionMsg(`Error: ${err.detail || err.message}`);
    }
  };

  const handleCreateMaint = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!token || !maintDesc.trim()) return;
    try {
      await api.stationMaintenance.create(token, nodeId, {
        request_number: maintNum.trim(),
        maintenance_type: "CORRECTIVE",
        asset_type: "DISPENSER",
        description: maintDesc.trim(),
      });
      setActionMsg(`Maintenance ticket ${maintNum} created.`);
      setMaintDesc("");
      await fetchStationData();
    } catch (err: any) {
      setActionMsg(`Error: ${err.detail || err.message}`);
    }
  };

  const handleStartAudit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!token || !auditNum.trim()) return;
    try {
      const today = new Date().toISOString().split("T")[0];
      await api.stationAudit.create(token, nodeId, {
        audit_number: auditNum.trim(),
        audit_date: today,
      });
      setActionMsg(`Station Audit ${auditNum} started.`);
      await fetchStationData();
    } catch (err: any) {
      setActionMsg(`Error: ${err.detail || err.message}`);
    }
  };

  if (!isAuthenticated) return <LoadingState message="Authenticating…" />;
  if (loading) return <LoadingState message="Loading station data…" />;
  if (error) return <ErrorState message={error} />;

  const openShiftsCount = shifts.filter((s) => s.status === "OPEN" || s.status === "IN_PROGRESS").length;
  const totalVolume = shifts.reduce((acc, s) => acc + Number(s.total_volume_litres || 0), 0);
  const totalVariance = shifts.reduce((acc, s) => acc + Number(s.variance || 0), 0);

  return (
    <ProtectedRoute workspace="station">
      <WorkspaceShell title="Station Operations">
        <div className="flex flex-col gap-6">
          {user && (
            <Card className="p-4">
              <div className="flex items-center justify-between">
                <div className="flex items-center gap-3">
                  <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-blue-100 text-blue-700 font-bold">
                    RO
                  </div>
                  <div>
                    <h3 className="font-semibold text-slate-900">Apex Central Station (RO-001)</h3>
                    <p className="text-xs text-slate-500">
                      Signed in as {user.full_name} • {availableTabs.length} role-permitted modules
                    </p>
                  </div>
                </div>
                <span className="rounded-full bg-emerald-50 px-2.5 py-1 text-xs font-medium text-emerald-700 border border-emerald-200">
                  Station Online
                </span>
              </div>
            </Card>
          )}

          {/* Role-Scoped KPIs */}
          <section className="grid grid-cols-2 gap-4 sm:grid-cols-4">
            {canViewShifts && <StatCard label="Active Shifts" value={openShiftsCount} />}
            {canViewShifts && <StatCard label="Sales Volume" value={totalVolume.toFixed(2)} unit="L" />}
            {canViewShifts && <StatCard label="Cash Variance" value={totalVariance.toFixed(2)} unit="INR" />}
            {canViewTanks && <StatCard label="Storage Tanks" value={tanks.length} />}
            {canViewAudits && !canViewShifts && <StatCard label="Station Audits" value={audits.length} />}
            {canViewCompliance && !canViewShifts && <StatCard label="Compliance Items" value={complianceItems.length} />}
          </section>

          {actionMsg && (
            <div className="flex items-center justify-between rounded-lg border border-blue-200 bg-blue-50 px-4 py-2 text-sm text-blue-800">
              <span>{actionMsg}</span>
              <button onClick={() => setActionMsg(null)} className="text-xs font-semibold underline">
                Dismiss
              </button>
            </div>
          )}

          {/* Role-Gated Tab Bar */}
          {availableTabs.length > 0 && (
            <div className="flex flex-wrap gap-2 border-b border-slate-200">
              {availableTabs.map((tab) => (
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
          )}

          {/* Tab: Shifts & Readings */}
          {activeTab === "shifts" && canViewShifts && (
            <div className="flex flex-col gap-6">
              {canOpenShift && (
                <Card className="p-4">
                  <form onSubmit={handleOpenShift} className="flex flex-wrap items-end gap-4">
                    <div>
                      <label className="block text-xs font-medium text-slate-600">New Shift Number</label>
                      <input
                        type="text"
                        required
                        value={newShiftNum}
                        onChange={(e) => setNewShiftNum(e.target.value)}
                        className="mt-1 rounded-md border border-slate-300 px-3 py-1.5 text-sm font-mono"
                      />
                    </div>
                    <button
                      type="submit"
                      disabled={openingShift}
                      className="rounded-md bg-blue-600 px-4 py-2 text-sm font-medium text-white hover:bg-blue-700 disabled:opacity-50"
                    >
                      {openingShift ? "Opening…" : "+ Open New Shift"}
                    </button>
                  </form>
                </Card>
              )}

              {shifts.length === 0 ? (
                <EmptyState
                  title="No shifts recorded"
                  description={canOpenShift ? "Use '+ Open New Shift' above to start forecourt operations." : "No shifts available to view."}
                />
              ) : (
                <div className="rounded-lg border border-slate-200 bg-white overflow-hidden">
                  <table className="w-full text-left text-sm">
                    <thead>
                      <tr className="bg-slate-50 border-b border-slate-200">
                        <th className="px-4 py-2 font-medium text-slate-600">Shift #</th>
                        <th className="px-4 py-2 font-medium text-slate-600">Status</th>
                        <th className="px-4 py-2 font-medium text-slate-600">Volume (L)</th>
                        <th className="px-4 py-2 font-medium text-slate-600">Variance (INR)</th>
                        {(canCloseShift || canVerifyShift) && (
                          <th className="px-4 py-2 font-medium text-slate-600">Action</th>
                        )}
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-100">
                      {shifts.slice(0, 10).map((s) => (
                        <tr key={s.id}>
                          <td className="px-4 py-3 font-mono text-slate-800">{s.shift_number}</td>
                          <td className="px-4 py-3">
                            <Badge variant={s.status === "VERIFIED" ? "success" : s.status === "EXCEPTION" ? "danger" : "info"}>
                              {s.status}
                            </Badge>
                          </td>
                          <td className="px-4 py-3 text-slate-800">{Number(s.total_volume_litres || 0).toFixed(2)}</td>
                          <td className="px-4 py-3 text-slate-800">{Number(s.variance || 0).toFixed(2)}</td>
                          {(canCloseShift || canVerifyShift) && (
                            <td className="px-4 py-3">
                              {s.status === "OPEN" && canCloseShift && (
                                <button
                                  onClick={() => handleCloseShift(s.id, s.shift_number)}
                                  className="rounded bg-slate-900 px-2.5 py-1 text-xs font-medium text-white hover:bg-slate-700"
                                >
                                  Close Shift
                                </button>
                              )}
                              {(s.status === "CLOSED" || s.status === "EXCEPTION") && canVerifyShift && (
                                <button
                                  onClick={() => handleVerifyShift(s.id, s.shift_number)}
                                  className="rounded bg-emerald-600 px-2.5 py-1 text-xs font-medium text-white hover:bg-emerald-700"
                                >
                                  Verify Shift
                                </button>
                              )}
                              {s.status === "VERIFIED" && <span className="text-xs text-slate-400">Locked</span>}
                            </td>
                          )}
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </div>
          )}

          {/* Tab: Tanks & Fuel Receipts */}
          {activeTab === "tanks" && (canViewTanks || canViewReceipts) && (
            <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
              <Card className="p-5">
                <h3 className="mb-3 text-base font-semibold text-slate-900">Storage Tanks ({tanks.length})</h3>
                {tanks.length === 0 ? (
                  <p className="text-sm text-slate-500">No storage tanks configured.</p>
                ) : (
                  tanks.map((t) => (
                    <div key={t.id} className="flex items-center justify-between border-b border-slate-100 py-2 text-sm last:border-0">
                      <div>
                        <p className="font-semibold text-slate-900">{t.label} ({t.code})</p>
                        <p className="text-xs text-slate-500">Capacity: {Number(t.capacity_litres).toLocaleString("en-IN")} L</p>
                      </div>
                      <Badge variant="success">{t.status ?? "ACTIVE"}</Badge>
                    </div>
                  ))
                )}
              </Card>

              <Card className="p-5">
                <h3 className="mb-3 text-base font-semibold text-slate-900">Tanker Fuel Receipts ({receipts.length})</h3>
                {receipts.length === 0 ? (
                  <p className="text-sm text-slate-500">No tanker receipts recorded yet.</p>
                ) : (
                  receipts.map((r) => (
                    <div key={r.id} className="flex items-center justify-between border-b border-slate-100 py-2 text-sm last:border-0">
                      <div>
                        <p className="font-mono font-semibold text-slate-900">{r.receipt_number}</p>
                        <p className="text-xs text-slate-500">Received: {Number(r.received_volume_litres).toLocaleString("en-IN")} L</p>
                      </div>
                      <Badge variant="success">{r.status}</Badge>
                    </div>
                  ))
                )}
              </Card>
            </div>
          )}

          {/* Tab: Local Credit */}
          {activeTab === "credit" && canViewCredit && (
            <div className="flex flex-col gap-4">
              {canManageCredit && (
                <Card className="p-4">
                  <form onSubmit={handleCreateCreditCustomer} className="flex flex-wrap items-end gap-3 text-sm">
                    <div>
                      <label className="block text-xs font-medium text-slate-600">Customer Name</label>
                      <input
                        type="text"
                        required
                        placeholder="e.g., City Transport Co"
                        value={custName}
                        onChange={(e) => setCustName(e.target.value)}
                        className="mt-1 rounded border border-slate-300 px-3 py-1.5 text-sm"
                      />
                    </div>
                    <div>
                      <label className="block text-xs font-medium text-slate-600">Credit Limit (₹)</label>
                      <input
                        type="number"
                        required
                        value={custLimit}
                        onChange={(e) => setCustLimit(e.target.value)}
                        className="mt-1 w-32 rounded border border-slate-300 px-3 py-1.5 text-sm"
                      />
                    </div>
                    <button
                      type="submit"
                      className="rounded-md bg-blue-600 px-4 py-2 text-sm font-medium text-white hover:bg-blue-700"
                    >
                      + Add Credit Customer
                    </button>
                  </form>
                </Card>
              )}

              <Card className="overflow-hidden">
                <table className="w-full text-left text-sm">
                  <thead className="border-b border-slate-200 bg-slate-50 text-xs font-semibold uppercase text-slate-500">
                    <tr>
                      <th className="px-4 py-3">Customer</th>
                      <th className="px-4 py-3">Credit Limit (₹)</th>
                      <th className="px-4 py-3">Current Balance (₹)</th>
                      <th className="px-4 py-3">Status</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {creditCustomers.map((c) => (
                      <tr key={c.id}>
                        <td className="px-4 py-3 font-medium text-slate-900">{c.customer_name}</td>
                        <td className="px-4 py-3">₹{Number(c.credit_limit).toLocaleString("en-IN")}</td>
                        <td className="px-4 py-3 font-semibold">₹{Number(c.current_balance).toLocaleString("en-IN")}</td>
                        <td className="px-4 py-3"><Badge variant={c.is_active ? "success" : "danger"}>{c.is_active ? "ACTIVE" : "BLOCKED"}</Badge></td>
                      </tr>
                    ))}
                    {creditCustomers.length === 0 && (
                      <tr><td colSpan={4} className="px-4 py-6 text-center text-slate-500">No local credit customers.</td></tr>
                    )}
                  </tbody>
                </table>
              </Card>
            </div>
          )}

          {/* Tab: Maintenance & Compliance */}
          {activeTab === "maintenance" && (canViewMaint || canViewCompliance) && (
            <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
              {canViewMaint && (
                <Card className="p-5">
                  <h3 className="mb-3 text-base font-semibold text-slate-900">Maintenance Requests ({maintRequests.length})</h3>
                  {canManageMaint && (
                    <form onSubmit={handleCreateMaint} className="mb-4 flex flex-col gap-2 border-b border-slate-100 pb-4 text-xs">
                      <div className="flex gap-2">
                        <input
                          type="text"
                          required
                          value={maintNum}
                          onChange={(e) => setMaintNum(e.target.value)}
                          className="w-32 rounded border border-slate-300 px-2 py-1 font-mono"
                          placeholder="MNT-01"
                        />
                        <input
                          type="text"
                          required
                          value={maintDesc}
                          onChange={(e) => setMaintDesc(e.target.value)}
                          className="flex-1 rounded border border-slate-300 px-2 py-1"
                          placeholder="Issue description..."
                        />
                        <button type="submit" className="rounded bg-blue-600 px-3 py-1 font-medium text-white hover:bg-blue-700">
                          + Log
                        </button>
                      </div>
                    </form>
                  )}
                  {maintRequests.map((m) => (
                    <div key={m.id} className="flex items-center justify-between border-b border-slate-100 py-2 text-sm last:border-0">
                      <div>
                        <p className="font-mono text-xs font-semibold text-slate-900">{m.request_number}</p>
                        <p className="text-xs text-slate-600">{m.description}</p>
                      </div>
                      <Badge variant="default">{m.status}</Badge>
                    </div>
                  ))}
                  {maintRequests.length === 0 && <p className="text-sm text-slate-500">No maintenance tickets.</p>}
                </Card>
              )}

              {canViewCompliance && (
                <Card className="p-5">
                  <h3 className="mb-3 text-base font-semibold text-slate-900">Statutory Compliance ({complianceItems.length})</h3>
                  {complianceItems.map((ci) => (
                    <div key={ci.id} className="flex items-center justify-between border-b border-slate-100 py-2 text-sm last:border-0">
                      <div>
                        <p className="font-semibold text-slate-900">{ci.item_type} ({ci.authority})</p>
                        <p className="text-xs text-slate-500">Exp: {ci.expiry_date ?? "N/A"}</p>
                      </div>
                      <Badge variant="success">{ci.is_active ? "VALID" : "EXPIRED"}</Badge>
                    </div>
                  ))}
                  {complianceItems.length === 0 && <p className="text-sm text-slate-500">No compliance records.</p>}
                </Card>
              )}
            </div>
          )}

          {/* Tab: Station Audits */}
          {activeTab === "audits" && canViewAudits && (
            <div className="flex flex-col gap-4">
              {canConductAudit && (
                <Card className="p-4">
                  <form onSubmit={handleStartAudit} className="flex flex-wrap items-end gap-3 text-sm">
                    <div>
                      <label className="block text-xs font-medium text-slate-600">Audit Number</label>
                      <input
                        type="text"
                        required
                        value={auditNum}
                        onChange={(e) => setAuditNum(e.target.value)}
                        className="mt-1 rounded border border-slate-300 px-3 py-1.5 font-mono text-sm"
                      />
                    </div>
                    <button
                      type="submit"
                      className="rounded-md bg-blue-600 px-4 py-2 text-sm font-medium text-white hover:bg-blue-700"
                    >
                      + Start Station Audit
                    </button>
                  </form>
                </Card>
              )}

              <Card className="overflow-hidden">
                <table className="w-full text-left text-sm">
                  <thead className="border-b border-slate-200 bg-slate-50 text-xs font-semibold uppercase text-slate-500">
                    <tr>
                      <th className="px-4 py-3">Audit #</th>
                      <th className="px-4 py-3">Audit Date</th>
                      <th className="px-4 py-3">Status</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {audits.map((a) => (
                      <tr key={a.id}>
                        <td className="px-4 py-3 font-mono text-xs font-semibold">{a.audit_number}</td>
                        <td className="px-4 py-3 text-slate-600">{a.audit_date}</td>
                        <td className="px-4 py-3"><Badge variant="info">{a.status}</Badge></td>
                      </tr>
                    ))}
                    {audits.length === 0 && (
                      <tr><td colSpan={3} className="px-4 py-6 text-center text-slate-500">No station audits recorded.</td></tr>
                    )}
                  </tbody>
                </table>
              </Card>
            </div>
          )}
        </div>
      </WorkspaceShell>
    </ProtectedRoute>
  );
}
