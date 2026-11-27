"use client";

import { useEffect, useState, useCallback } from "react";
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

export default function StationPage() {
  const { user, isAuthenticated, accessToken } = useAuth();
  const [nodeId] = useState<string>("b0000000-0000-0000-0000-000000000001");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [actionMsg, setActionMsg] = useState<string | null>(null);

  const [newShiftNum, setNewShiftNum] = useState("SHF-001");
  const [openingShift, setOpeningShift] = useState(false);

  const [stats, setStats] = useState({
    activeShifts: 0,
    salesVolume: 0,
    cashVariance: 0,
    tankLevel: 0,
  });

  const [shifts, setShifts] = useState<any[]>([]);
  const token = accessToken || "";

  const fetchStats = useCallback(async () => {
    if (!token) {
      setLoading(false);
      return;
    }
    try {
      if (nodeId) {
        const shiftList = await api.stationShifts.list(token, nodeId);
        const openShifts = shiftList.filter((s: any) => s.status === "OPEN" || s.status === "IN_PROGRESS");
        const totalVolume = shiftList.reduce((acc: number, s: any) => acc + Number(s.total_volume_litres || 0), 0);
        const totalVariance = shiftList.reduce((acc: number, s: any) => acc + Number(s.variance || 0), 0);

        setStats({
          activeShifts: openShifts.length,
          salesVolume: totalVolume,
          cashVariance: totalVariance,
          tankLevel: 75,
        });
        setShifts(shiftList.slice(0, 10));
        setError(null);
      }
    } catch (err: any) {
      console.warn("Could not load station shifts:", err);
      setStats({
        activeShifts: 0,
        salesVolume: 0,
        cashVariance: 0,
        tankLevel: 75,
      });
    } finally {
      setLoading(false);
    }
  }, [token, nodeId]);

  useEffect(() => {
    if (isAuthenticated && token) {
      setLoading(true);
      fetchStats();
    }
  }, [isAuthenticated, token, fetchStats]);

  const handleOpenShift = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!token || !newShiftNum.trim()) return;
    setOpeningShift(true);
    try {
      await api.stationShifts.open(token, nodeId, { shift_number: newShiftNum.trim() });
      setActionMsg(`Shift ${newShiftNum.trim()} opened.`);
      setNewShiftNum(`SHF-${Math.floor(1000 + Math.random() * 9000)}`);
      await fetchStats();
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
      await fetchStats();
    } catch (err: any) {
      setActionMsg(`Error closing shift: ${err.detail || err.message}`);
    }
  };

  const handleVerifyShift = async (shiftId: string, shiftNumber: string) => {
    if (!token) return;
    try {
      await api.stationShifts.verify(token, nodeId, shiftId);
      setActionMsg(`Shift ${shiftNumber} verified.`);
      await fetchStats();
    } catch (err: any) {
      setActionMsg(`Error verifying shift: ${err.detail || err.message}`);
    }
  };

  if (!isAuthenticated) return <LoadingState message="Authenticating…" />;
  if (loading) return <LoadingState message="Loading station data…" />;
  if (error) return <ErrorState message={error} />;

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
                    <p className="text-xs text-slate-500">Forecourt Node: {nodeId} • Active Dealer Tenant</p>
                  </div>
                </div>
                <span className="rounded-full bg-emerald-50 px-2.5 py-1 text-xs font-medium text-emerald-700 border border-emerald-200">
                  Station Online
                </span>
              </div>
            </Card>
          )}

          <section>
            <h2 className="mb-3 text-sm font-semibold uppercase tracking-wide text-slate-500">
              Today&apos;s Overview
            </h2>
            <div className="grid grid-cols-2 gap-4 sm:grid-cols-4">
              <StatCard label="Active Shifts" value={stats.activeShifts} />
              <StatCard label="Sales Volume" value={stats.salesVolume.toFixed(2)} unit="L" />
              <StatCard label="Cash Variance" value={stats.cashVariance.toFixed(2)} unit="INR" />
              <StatCard label="Tank Level" value={stats.tankLevel} unit="%" />
            </div>
          </section>

          {actionMsg && (
            <div className="flex items-center justify-between rounded-lg border border-blue-200 bg-blue-50 px-4 py-2 text-sm text-blue-800">
              <span>{actionMsg}</span>
              <button onClick={() => setActionMsg(null)} className="text-xs font-semibold underline">
                Dismiss
              </button>
            </div>
          )}

          {/* Open Shift Form */}
          <section>
            <h2 className="mb-3 text-sm font-semibold uppercase tracking-wide text-slate-500">
              Shift Control
            </h2>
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
          </section>

          {/* Current Shifts */}
          <section>
            <div className="flex items-center justify-between mb-3">
              <h2 className="text-sm font-semibold uppercase tracking-wide text-slate-500">
                Shifts ({shifts.length})
              </h2>
            </div>
            {shifts.length === 0 ? (
              <EmptyState
                title="No shifts recorded"
                description="Use '+ Open New Shift' above to start forecourt operations."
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
                      <th className="px-4 py-2 font-medium text-slate-600">Action</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {shifts.map((s) => (
                      <tr key={s.id}>
                        <td className="px-4 py-3 font-mono text-slate-800">{s.shift_number}</td>
                        <td className="px-4 py-3">
                          <Badge variant={s.status === "VERIFIED" ? "success" : s.status === "EXCEPTION" ? "danger" : "info"}>
                            {s.status}
                          </Badge>
                        </td>
                        <td className="px-4 py-3 text-slate-800">
                          {Number(s.total_volume_litres || 0).toFixed(2)}
                        </td>
                        <td className="px-4 py-3 text-slate-800">
                          {Number(s.variance || 0).toFixed(2)}
                        </td>
                        <td className="px-4 py-3">
                          {s.status === "OPEN" && (
                            <button
                              onClick={() => handleCloseShift(s.id, s.shift_number)}
                              className="rounded bg-slate-900 px-2.5 py-1 text-xs font-medium text-white hover:bg-slate-700"
                            >
                              Close Shift
                            </button>
                          )}
                          {(s.status === "CLOSED" || s.status === "EXCEPTION") && (
                            <button
                              onClick={() => handleVerifyShift(s.id, s.shift_number)}
                              className="rounded bg-emerald-600 px-2.5 py-1 text-xs font-medium text-white hover:bg-emerald-700"
                            >
                              Verify Shift
                            </button>
                          )}
                          {s.status === "VERIFIED" && (
                            <span className="text-xs text-slate-400">Locked</span>
                          )}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </section>
        </div>
      </WorkspaceShell>
    </ProtectedRoute>
  );
}
