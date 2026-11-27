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
import { api, PlatformStatsResponse, TenantSummaryResponse } from "@/lib/api";
import { useAuth } from "@/contexts/AuthContext";

export default function ControlPage() {
  return (
    <ProtectedRoute workspace="control">
      <WorkspaceShell title="Control Plane">
        <ControlDashboard />
      </WorkspaceShell>
    </ProtectedRoute>
  );
}

function ControlDashboard() {
  const { accessToken, isAuthenticated } = useAuth();
  const [stats, setStats] = useState<PlatformStatsResponse | null>(null);
  const [tenants, setTenants] = useState<TenantSummaryResponse[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const fetchControlData = useCallback(async () => {
    if (!accessToken) {
      setLoading(false);
      return;
    }
    try {
      const [statsRes, tenantsRes] = await Promise.all([
        api.platform.stats(accessToken),
        api.platform.tenants(accessToken),
      ]);
      setStats(statsRes);
      setTenants(tenantsRes);
      setError(null);
    } catch (err: any) {
      setError(err.detail || err.message || "Failed to load platform control data.");
    } finally {
      setLoading(false);
    }
  }, [accessToken]);

  useEffect(() => {
    if (isAuthenticated && accessToken) {
      setLoading(true);
      fetchControlData();
    }
  }, [isAuthenticated, accessToken, fetchControlData]);

  if (loading) return <LoadingState message="Loading platform telemetry…" />;
  if (error) return <ErrorState message={error} />;

  return (
    <div className="flex flex-col gap-6">
      <section>
        <div className="mb-3 flex items-center justify-between">
          <h2 className="text-sm font-semibold uppercase tracking-wide text-slate-500">
            Platform Health
          </h2>
          {stats && (
            <span className="rounded-full bg-emerald-50 px-2.5 py-0.5 text-xs font-medium text-emerald-700 border border-emerald-200">
              v{stats.system_version} • RLS Enforced
            </span>
          )}
        </div>
        <div className="grid grid-cols-2 gap-4 sm:grid-cols-4">
          <StatCard label="Active Tenants" value={stats?.active_tenants ?? 0} />
          <StatCard label="Active Sessions" value={stats?.active_sessions ?? 0} />
          <StatCard label="API Errors (1h)" value={stats?.api_errors_1h ?? 0} />
          <StatCard label="Pending Migrations" value={stats?.pending_migrations ?? 0} />
        </div>
      </section>

      <section>
        <h2 className="mb-3 text-sm font-semibold uppercase tracking-wide text-slate-500">
          Registered Tenants ({tenants.length})
        </h2>
        <Card className="overflow-hidden">
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="border-b border-slate-200 bg-slate-50 text-xs font-semibold uppercase text-slate-500">
                <tr>
                  <th className="px-4 py-3">Tenant Name</th>
                  <th className="px-4 py-3">Slug</th>
                  <th className="px-4 py-3">Type</th>
                  <th className="px-4 py-3">Status</th>
                  <th className="px-4 py-3">Tenant ID</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {tenants.map((t) => (
                  <tr key={t.id} className="hover:bg-slate-50">
                    <td className="px-4 py-3 font-medium text-slate-900">{t.name}</td>
                    <td className="px-4 py-3 font-mono text-xs text-slate-600">{t.slug}</td>
                    <td className="px-4 py-3">
                      <Badge variant="default">{t.tenant_type}</Badge>
                    </td>
                    <td className="px-4 py-3">
                      <Badge variant={t.status === "ACTIVE" ? "success" : "warning"}>
                        {t.status}
                      </Badge>
                    </td>
                    <td className="px-4 py-3 font-mono text-xs text-slate-400">{t.id}</td>
                  </tr>
                ))}
                {tenants.length === 0 && (
                  <tr>
                    <td colSpan={5} className="px-4 py-8 text-center text-slate-500">
                      No tenants registered.
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
        </Card>
      </section>
    </div>
  );
}
