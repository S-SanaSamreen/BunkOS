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

  const [tenantName, setTenantName] = useState("");
  const [tenantSlug, setTenantSlug] = useState("");
  const [tenantType, setTenantType] = useState("DEALER");
  const [submitting, setSubmitting] = useState(false);
  const [actionMsg, setActionMsg] = useState<string | null>(null);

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

  const handleProvisionTenant = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!accessToken || !tenantName.trim() || !tenantSlug.trim()) return;
    setSubmitting(true);
    try {
      await api.platform.createTenant(accessToken, {
        name: tenantName.trim(),
        slug: tenantSlug.trim(),
        tenant_type: tenantType,
      });
      setActionMsg(`Tenant "${tenantName.trim()}" provisioned.`);
      setTenantName("");
      setTenantSlug("");
      await fetchControlData();
    } catch (err: any) {
      setActionMsg(`Error: ${err.detail || err.message}`);
    } finally {
      setSubmitting(false);
    }
  };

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

      {actionMsg && (
        <div className="flex items-center justify-between rounded-lg border border-blue-200 bg-blue-50 px-4 py-2 text-sm text-blue-800">
          <span>{actionMsg}</span>
          <button onClick={() => setActionMsg(null)} className="text-xs font-semibold underline">
            Dismiss
          </button>
        </div>
      )}

      <section>
        <h2 className="mb-3 text-sm font-semibold uppercase tracking-wide text-slate-500">
          Provision New Tenant
        </h2>
        <Card className="p-4">
          <form onSubmit={handleProvisionTenant} className="flex flex-wrap items-end gap-4">
            <div className="min-w-[200px] flex-1">
              <label className="block text-xs font-medium text-slate-600">Tenant Name</label>
              <input
                type="text"
                required
                placeholder="e.g., Deccan Highway Fuels"
                value={tenantName}
                onChange={(e) => setTenantName(e.target.value)}
                className="mt-1 w-full rounded-md border border-slate-300 px-3 py-1.5 text-sm"
              />
            </div>
            <div className="min-w-[160px]">
              <label className="block text-xs font-medium text-slate-600">Slug</label>
              <input
                type="text"
                required
                placeholder="e.g., deccan-fuels"
                value={tenantSlug}
                onChange={(e) => setTenantSlug(e.target.value)}
                className="mt-1 w-full rounded-md border border-slate-300 px-3 py-1.5 text-sm font-mono"
              />
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-600">Tenant Type</label>
              <select
                value={tenantType}
                onChange={(e) => setTenantType(e.target.value)}
                className="mt-1 rounded-md border border-slate-300 px-3 py-1.5 text-sm"
              >
                <option value="OMC">OMC</option>
                <option value="MAIN_DISTRIBUTOR">MAIN_DISTRIBUTOR</option>
                <option value="DEALER">DEALER</option>
                <option value="SUB_DEALER">SUB_DEALER</option>
              </select>
            </div>
            <button
              type="submit"
              disabled={submitting}
              className="rounded-md bg-blue-600 px-4 py-2 text-sm font-medium text-white hover:bg-blue-700 disabled:opacity-50"
            >
              {submitting ? "Provisioning…" : "+ Provision Tenant"}
            </button>
          </form>
        </Card>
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
