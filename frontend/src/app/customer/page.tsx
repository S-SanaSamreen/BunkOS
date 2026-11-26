"use client";

import { ProtectedRoute } from "@/components/layout/ProtectedRoute";
import { WorkspaceShell } from "@/components/layout/WorkspaceShell";
import { StatCard, EmptyState } from "@/components/ui";

export default function CustomerPage() {
  return (
    <ProtectedRoute workspace="customer">
      <WorkspaceShell title="Customer Portal">
        <CustomerDashboard />
      </WorkspaceShell>
    </ProtectedRoute>
  );
}

function CustomerDashboard() {
  return (
    <div className="flex flex-col gap-6">
      <section>
        <h2 className="mb-3 text-sm font-semibold uppercase tracking-wide text-slate-500">
          Account Summary
        </h2>
        <div className="grid grid-cols-2 gap-4 sm:grid-cols-4">
          <StatCard label="Active Accounts" value="—" />
          <StatCard label="Fleet Vehicles" value="—" />
          <StatCard label="Outstanding Balance" value="—" unit="INR" />
          <StatCard label="Transactions (30d)" value="—" />
        </div>
      </section>

      <section>
        <h2 className="mb-3 text-sm font-semibold uppercase tracking-wide text-slate-500">
          Recent Transactions
        </h2>
        <EmptyState
          title="No transactions"
          description="Customer transaction history will be available in Phase 4."
        />
      </section>
    </div>
  );
}
