"use client";

import { ProtectedRoute } from "@/components/layout/ProtectedRoute";
import { WorkspaceShell } from "@/components/layout/WorkspaceShell";
import { StatCard, EmptyState, Card } from "@/components/ui";

export default function StationPage() {
  return (
    <ProtectedRoute workspace="station">
      <WorkspaceShell title="Station Operations">
        <StationDashboard />
      </WorkspaceShell>
    </ProtectedRoute>
  );
}

function StationDashboard() {
  return (
    <div className="flex flex-col gap-6">
      <section>
        <h2 className="mb-3 text-sm font-semibold uppercase tracking-wide text-slate-500">
          Today&apos;s Overview
        </h2>
        <div className="grid grid-cols-2 gap-4 sm:grid-cols-4">
          <StatCard label="Active Shifts" value="2" />
          <StatCard label="Sales Volume" value="—" unit="KL" />
          <StatCard label="Cash Variance" value="—" unit="INR" />
          <StatCard label="Tank Level" value="—" unit="%" />
        </div>
      </section>

      <section>
        <h2 className="mb-3 text-sm font-semibold uppercase tracking-wide text-slate-500">
          Current Shifts
        </h2>
        <EmptyState
          title="No active shifts"
          description="Open a shift to begin recording dispenser readings and sales."
        />
      </section>

      <section>
        <h2 className="mb-3 text-sm font-semibold uppercase tracking-wide text-slate-500">
          Recent Alerts
        </h2>
        <Card>
          <p className="text-sm text-slate-500">No alerts at this time.</p>
        </Card>
      </section>
    </div>
  );
}
