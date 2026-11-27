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
  const [nodeId, setNodeId] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [stats, setStats] = useState({
    activeShifts: 0,
    salesVolume: 0,
    cashVariance: 0,
    tankLevel: 0,
  });

  const [shifts, setShifts] = useState<any[]>([]);

  const token = accessToken || "";

  const fetchStats = useCallback(async () => {
    if (!token || !nodeId) return;
    try {
      const [shiftList] = await Promise.all([
        api.stationShifts.list(token, nodeId),
      ]);
      const openShifts = shiftList.filter((s: any) => s.status === "OPEN" || s.status === "IN_PROGRESS");
      const totalVolume = shiftList.reduce((acc: number, s: any) => acc + Number(s.total_volume_litres || 0), 0);
      const totalVariance = shiftList.reduce((acc: number, s: any) => acc + Number(s.variance || 0), 0);

      setStats({
        activeShifts: openShifts.length,
        salesVolume: totalVolume,
        cashVariance: totalVariance,
        tankLevel: 75,
      });
      setShifts(shiftList.slice(0, 5));
    } catch (err: any) {
      setError(err.detail || "Failed to load station data");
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

  if (!isAuthenticated) return <LoadingState message="Authenticating…" />;
  if (loading) return <LoadingState message="Loading station data…" />;
  if (error) return <ErrorState message={error} />;

  return (
    <ProtectedRoute workspace="station">
      <WorkspaceShell title="Station Operations">
        <div className="flex flex-col gap-6">
          {user && (
            <Card className="p-4">
              <div className="flex items-center gap-4">
                <span className="text-sm font-medium text-slate-600">Active Station:</span>
                <span className="text-sm font-mono text-slate-900">{user.active_tenant_id.slice(0, 8)}…</span>
                <span className="ml-auto text-xs text-slate-400">Node: {nodeId || "Select a station"}</span>
              </div>
            </Card>
          )}

          {/* Stats Overview */}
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

          {/* Current Shifts */}
          <section>
            <div className="flex items-center justify-between mb-3">
              <h2 className="text-sm font-semibold uppercase tracking-wide text-slate-500">
                Current Shifts
              </h2>
            </div>
            {shifts.length === 0 ? (
              <EmptyState
                title="No active shifts"
                description="Open a shift to begin recording dispenser readings and sales."
              />
            ) : (
              <div className="rounded-lg border border-slate-200 bg-white overflow-hidden">
                <table className="w-full text-left text-sm">
                  <thead>
                    <tr className="bg-slate-50">
                      <th className="px-4 py-2 font-medium text-slate-600">Shift #</th>
                      <th className="px-4 py-2 font-medium text-slate-600">Status</th>
                      <th className="px-4 py-2 font-medium text-slate-600">Volume (L)</th>
                      <th className="px-4 py-2 font-medium text-slate-600">Variance (INR)</th>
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
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </section>

          {/* Recent Alerts */}
          <section>
            <h2 className="mb-3 text-sm font-semibold uppercase tracking-wide text-slate-500">
              Recent Alerts
            </h2>
            <Card>
              <p className="text-sm text-slate-500">
                {stats.cashVariance !== 0
                  ? `Cash variance of ₹${Math.abs(stats.cashVariance).toFixed(2)} detected across recent shifts.`
                  : "No alerts at this time."
                }
              </p>
            </Card>
          </section>
        </div>
      </WorkspaceShell>
    </ProtectedRoute>
  );
}
