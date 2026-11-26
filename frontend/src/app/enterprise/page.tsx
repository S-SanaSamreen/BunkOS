"use client";

import { ProtectedRoute } from "@/components/layout/ProtectedRoute";
import { WorkspaceShell } from "@/components/layout/WorkspaceShell";
import { StatCard, EmptyState } from "@/components/ui";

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
  return (
    <div className="flex flex-col gap-6">
      <section>
        <h2 className="mb-3 text-sm font-semibold uppercase tracking-wide text-slate-500">
          Enterprise Summary
        </h2>
        <div className="grid grid-cols-2 gap-4 sm:grid-cols-4">
          <StatCard label="Business Units" value="—" />
          <StatCard label="Legal Entities" value="—" />
          <StatCard label="Active Nodes" value="—" />
          <StatCard label="Partner Relationships" value="—" />
        </div>
      </section>

      <section>
        <h2 className="mb-3 text-sm font-semibold uppercase tracking-wide text-slate-500">
          Network Map
        </h2>
        <EmptyState
          title="Network map coming in Phase 2"
          description="Enterprise network visualisation will be available after Phase 1 station rollout."
        />
      </section>
    </div>
  );
}
