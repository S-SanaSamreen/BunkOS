"use client";

import { ProtectedRoute } from "@/components/layout/ProtectedRoute";
import { WorkspaceShell } from "@/components/layout/WorkspaceShell";
import { StatCard, EmptyState } from "@/components/ui";

export default function NetworkPage() {
  return (
    <ProtectedRoute workspace="network">
      <WorkspaceShell title="Network Operations">
        <NetworkDashboard />
      </WorkspaceShell>
    </ProtectedRoute>
  );
}

function NetworkDashboard() {
  return (
    <div className="flex flex-col gap-6">
      <section>
        <h2 className="mb-3 text-sm font-semibold uppercase tracking-wide text-slate-500">
          Network Overview
        </h2>
        <div className="grid grid-cols-2 gap-4 sm:grid-cols-4">
          <StatCard label="Terminals" value="—" />
          <StatCard label="Depots" value="—" />
          <StatCard label="Active Trips" value="—" />
          <StatCard label="Pending Indents" value="—" />
        </div>
      </section>

      <section>
        <h2 className="mb-3 text-sm font-semibold uppercase tracking-wide text-slate-500">
          Movements
        </h2>
        <EmptyState
          title="No movements recorded"
          description="Terminal and logistics workflows will be available in Phase 3."
        />
      </section>
    </div>
  );
}
