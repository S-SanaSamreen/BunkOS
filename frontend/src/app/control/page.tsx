"use client";

import { ProtectedRoute } from "@/components/layout/ProtectedRoute";
import { WorkspaceShell } from "@/components/layout/WorkspaceShell";
import { StatCard, EmptyState } from "@/components/ui";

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
  return (
    <div className="flex flex-col gap-6">
      <section>
        <h2 className="mb-3 text-sm font-semibold uppercase tracking-wide text-slate-500">
          Platform Health
        </h2>
        <div className="grid grid-cols-2 gap-4 sm:grid-cols-4">
          <StatCard label="Active Tenants" value="—" />
          <StatCard label="Active Sessions" value="—" />
          <StatCard label="API Errors (1h)" value="—" />
          <StatCard label="Pending Migrations" value="—" />
        </div>
      </section>

      <section>
        <h2 className="mb-3 text-sm font-semibold uppercase tracking-wide text-slate-500">
          Tenants
        </h2>
        <EmptyState
          title="No tenants loaded"
          description="Tenant management will be available in Phase 1."
        />
      </section>
    </div>
  );
}
