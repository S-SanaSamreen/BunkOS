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
import { api, EnterpriseSummaryResponse, NodeSummaryResponse } from "@/lib/api";
import { useAuth } from "@/contexts/AuthContext";

export default function EnterprisePage() {
  return (
    <ProtectedRoute workspace="enterprise">
      <WorkspaceShell title="Enterprise">
        <EnterpriseDashboard />
      </WorkspaceShell>
    </ProtectedRoute>
  );
}

function EnterpriseDashboard() {
  const { accessToken, isAuthenticated } = useAuth();
  const [summary, setSummary] = useState<EnterpriseSummaryResponse | null>(null);
  const [nodes, setNodes] = useState<NodeSummaryResponse[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const fetchEnterprise = useCallback(async () => {
    if (!accessToken) {
      setLoading(false);
      return;
    }
    try {
      const [sumRes, nodesRes] = await Promise.all([
        api.enterprise.summary(accessToken),
        api.enterprise.nodes(accessToken),
      ]);
      setSummary(sumRes);
      setNodes(nodesRes);
      setError(null);
    } catch (err: any) {
      setError(err.detail || err.message || "Failed to load enterprise hierarchy.");
    } finally {
      setLoading(false);
    }
  }, [accessToken]);

  useEffect(() => {
    if (isAuthenticated && accessToken) {
      setLoading(true);
      fetchEnterprise();
    }
  }, [isAuthenticated, accessToken, fetchEnterprise]);

  if (loading) return <LoadingState message="Loading enterprise topology…" />;
  if (error) return <ErrorState message={error} />;

  return (
    <div className="flex flex-col gap-6">
      <section>
        <h2 className="mb-3 text-sm font-semibold uppercase tracking-wide text-slate-500">
          Enterprise Summary
        </h2>
        <div className="grid grid-cols-2 gap-4 sm:grid-cols-5">
          <StatCard label="Business Units" value={summary?.business_units ?? 0} />
          <StatCard label="Legal Entities" value={summary?.legal_entities ?? 0} />
          <StatCard label="Regions" value={summary?.regions ?? 0} />
          <StatCard label="Active Nodes" value={summary?.active_nodes ?? 0} />
          <StatCard label="Partner Links" value={summary?.partner_relationships ?? 0} />
        </div>
      </section>

      <section>
        <h2 className="mb-3 text-sm font-semibold uppercase tracking-wide text-slate-500">
          Operational Nodes & Network Topology ({nodes.length})
        </h2>
        <Card className="overflow-hidden">
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="border-b border-slate-200 bg-slate-50 text-xs font-semibold uppercase text-slate-500">
                <tr>
                  <th className="px-4 py-3">Node Code</th>
                  <th className="px-4 py-3">Facility Name</th>
                  <th className="px-4 py-3">Type</th>
                  <th className="px-4 py-3">Node ID</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {nodes.map((n) => (
                  <tr key={n.id} className="hover:bg-slate-50">
                    <td className="px-4 py-3 font-mono text-xs font-semibold text-slate-900">{n.code}</td>
                    <td className="px-4 py-3 font-medium text-slate-900">{n.name}</td>
                    <td className="px-4 py-3">
                      <Badge variant={n.node_type === "DEPOT" ? "info" : "success"}>{n.node_type}</Badge>
                    </td>
                    <td className="px-4 py-3 font-mono text-xs text-slate-400">{n.id}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Card>
      </section>
    </div>
  );
}
