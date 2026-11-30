"use client";

import { useEffect, useState, useCallback } from "react";
import { ProtectedRoute } from "@/components/layout/ProtectedRoute";
import { WorkspaceShell } from "@/components/layout/WorkspaceShell";
import { StatCard, Card, LoadingState, ErrorState } from "@/components/ui";
import { analyticsApi } from "@/lib/api";
import { useAuth } from "@/contexts/AuthContext";

type TabKey = "loss" | "anomalies" | "forecast" | "margins" | "scorecards" | "query" | "reports";

export default function IntelligencePage() {
  return (
    <ProtectedRoute workspace="intelligence">
      <WorkspaceShell title="Intelligence & Analytics">
        <IntelligenceDashboard />
      </WorkspaceShell>
    </ProtectedRoute>
  );
}

function IntelligenceDashboard() {
  const { accessToken, isAuthenticated } = useAuth();
  const [activeTab, setActiveTab] = useState<TabKey>("loss");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [lossSummary, setLossSummary] = useState<Record<string, unknown> | null>(null);
  const [outliers, setOutliers] = useState<Record<string, unknown> | null>(null);
  const [anomalies, setAnomalies] = useState<Record<string, unknown> | null>(null);
  const [forecast, setForecast] = useState<Record<string, unknown> | null>(null);
  const [margins, setMargins] = useState<Record<string, unknown> | null>(null);
  const [scorecards, setScorecards] = useState<Record<string, unknown> | null>(null);
  const [reports, setReports] = useState<Record<string, unknown> | null>(null);

  const [nlQuestion, setNlQuestion] = useState("show me transit loss summary");
  const [nlResult, setNlResult] = useState<Record<string, unknown> | null>(null);
  const [nlLoading, setNlLoading] = useState(false);

  const refreshData = useCallback(async () => {
    if (!accessToken) return;
    try {
      setLoading(true);
      setError(null);
      const [ls, ol, an, fc, mg, sc, rp] = await Promise.all([
        analyticsApi.getLossSummary(accessToken),
        analyticsApi.getLossOutliers(accessToken),
        analyticsApi.getMeterAnomalies(accessToken),
        analyticsApi.getDemandForecast(accessToken),
        analyticsApi.getMargins(accessToken),
        analyticsApi.getScorecards(accessToken),
        analyticsApi.listReports(accessToken),
      ]);
      setLossSummary(ls);
      setOutliers(ol);
      setAnomalies(an);
      setForecast(fc);
      setMargins(mg);
      setScorecards(sc);
      setReports(rp);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to load analytics");
    } finally {
      setLoading(false);
    }
  }, [accessToken]);

  useEffect(() => {
    if (isAuthenticated) refreshData();
  }, [isAuthenticated, refreshData]);

  const handleNlQuery = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!accessToken) return;
    setNlLoading(true);
    try {
      const result = await analyticsApi.nlQuery(accessToken, nlQuestion);
      setNlResult(result);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "NL query failed");
    } finally {
      setNlLoading(false);
    }
  };

  if (loading) return <LoadingState message="Loading intelligence data..." />;

  const outlierCount = (outliers as { outlier_count?: number })?.outlier_count ?? 0;
  const anomalyCount = (anomalies as { anomaly_count?: number })?.anomaly_count ?? 0;
  const forecastNodes = ((forecast as { forecasts?: unknown[] })?.forecasts ?? []).length;
  const scorecardCount = ((scorecards as { scorecards?: unknown[] })?.scorecards ?? []).length;

  const tabs: { key: TabKey; label: string }[] = [
    { key: "loss", label: "Loss Analytics" },
    { key: "anomalies", label: "Anomaly Detection" },
    { key: "forecast", label: "Demand Forecast" },
    { key: "margins", label: "Margin Analytics" },
    { key: "scorecards", label: "Dealer Scorecards" },
    { key: "query", label: "NL Query" },
    { key: "reports", label: "Report Builder" },
  ];

  return (
    <div className="space-y-6">
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <StatCard label="Excess Loss Incidents" value={outlierCount} unit="outliers" trend={outlierCount > 0 ? "down" : "neutral"} />
        <StatCard label="Shift Anomalies" value={anomalyCount} unit="flagged" trend={anomalyCount > 0 ? "down" : "neutral"} />
        <StatCard label="Forecast Nodes" value={forecastNodes} unit="nodes" />
        <StatCard label="Dealer Scorecards" value={scorecardCount} unit="partners" />
      </div>

      {error && <ErrorState message={error} />}

      <div className="border-b border-slate-800">
        <nav className="-mb-px flex space-x-6 overflow-x-auto" aria-label="Tabs">
          {tabs.map((tab) => (
            <button
              key={tab.key}
              onClick={() => setActiveTab(tab.key)}
              className={`whitespace-nowrap py-4 px-1 border-b-2 font-medium text-sm transition-colors ${
                activeTab === tab.key
                  ? "border-emerald-500 text-emerald-400"
                  : "border-transparent text-slate-400 hover:text-slate-200 hover:border-slate-700"
              }`}
            >
              {tab.label}
            </button>
          ))}
        </nav>
      </div>

      {activeTab === "loss" && (
        <div className="space-y-6">
          <Card className="space-y-4">
            <h3 className="text-base font-semibold text-slate-800">Transit Loss Summary (ANL-02)</h3>
            <p className="text-xs text-amber-600">{(lossSummary as { advisory_note?: string })?.advisory_note}</p>
            <div className="overflow-x-auto">
              <table className="w-full text-left text-sm text-slate-700">
                <thead className="border-b border-slate-200 text-xs uppercase text-slate-500 bg-slate-50">
                  <tr>
                    <th className="py-3 px-4">Vehicle</th>
                    <th className="py-3 px-4">Driver</th>
                    <th className="py-3 px-4">Trips</th>
                    <th className="py-3 px-4">Total Loss (KL)</th>
                    <th className="py-3 px-4">Avg Loss %</th>
                    <th className="py-3 px-4">Excess Count</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {((lossSummary as { rows?: Record<string, unknown>[] })?.rows ?? []).map((r, i) => (
                    <tr key={i} className="hover:bg-slate-50">
                      <td className="py-3 px-4 font-mono">{String(r.vehicle_number)}</td>
                      <td className="py-3 px-4">{String(r.driver_name)}</td>
                      <td className="py-3 px-4">{String(r.trip_count)}</td>
                      <td className="py-3 px-4 font-mono text-amber-600">{String(r.total_loss_kl)}</td>
                      <td className="py-3 px-4 font-mono">{String(r.avg_loss_pct)}%</td>
                      <td className="py-3 px-4">{String(r.excess_count)}</td>
                    </tr>
                  ))}
                  {((lossSummary as { rows?: unknown[] })?.rows ?? []).length === 0 && (
                    <tr><td colSpan={6} className="py-6 text-center text-slate-400">No loss records in period.</td></tr>
                  )}
                </tbody>
              </table>
            </div>
          </Card>
          <Card className="space-y-4">
            <h3 className="text-base font-semibold text-slate-800">Excess Loss Outliers</h3>
            <p className="text-xs text-amber-600">{(outliers as { advisory_note?: string })?.advisory_note}</p>
            <div className="overflow-x-auto">
              <table className="w-full text-left text-sm text-slate-700">
                <thead className="border-b border-slate-200 text-xs uppercase text-slate-500 bg-slate-50">
                  <tr>
                    <th className="py-3 px-4">Transfer No</th>
                    <th className="py-3 px-4">Vehicle</th>
                    <th className="py-3 px-4">Loss (KL)</th>
                    <th className="py-3 px-4">Loss %</th>
                    <th className="py-3 px-4">Allowable %</th>
                    <th className="py-3 px-4">Notes</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {((outliers as { outliers?: Record<string, unknown>[] })?.outliers ?? []).map((r, i) => (
                    <tr key={i} className="bg-rose-50">
                      <td className="py-3 px-4 font-mono">{String(r.transfer_number)}</td>
                      <td className="py-3 px-4">{String(r.vehicle_number)}</td>
                      <td className="py-3 px-4 font-mono text-rose-600">{String(r.loss_qty_kl)}</td>
                      <td className="py-3 px-4 font-mono text-rose-600">{String(r.loss_pct)}%</td>
                      <td className="py-3 px-4 font-mono">{String(r.allowable_loss_pct)}%</td>
                      <td className="py-3 px-4 text-xs text-slate-500">{String(r.investigation_notes ?? "—")}</td>
                    </tr>
                  ))}
                  {((outliers as { outliers?: unknown[] })?.outliers ?? []).length === 0 && (
                    <tr><td colSpan={6} className="py-6 text-center text-slate-400">No excess loss incidents.</td></tr>
                  )}
                </tbody>
              </table>
            </div>
          </Card>
        </div>
      )}

      {activeTab === "anomalies" && (
        <Card className="space-y-4">
          <h3 className="text-base font-semibold text-slate-800">Meter-to-Sales Anomalies (ANL-03)</h3>
          <p className="text-xs text-amber-600">{(anomalies as { advisory_note?: string })?.advisory_note}</p>
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm text-slate-700">
              <thead className="border-b border-slate-200 text-xs uppercase text-slate-500 bg-slate-50">
                <tr>
                  <th className="py-3 px-4">Shift No</th>
                  <th className="py-3 px-4">Node</th>
                  <th className="py-3 px-4">Volume (L)</th>
                  <th className="py-3 px-4">Expected Cash</th>
                  <th className="py-3 px-4">Actual Cash</th>
                  <th className="py-3 px-4">Variance</th>
                  <th className="py-3 px-4">Var %</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {((anomalies as { anomalies?: Record<string, unknown>[] })?.anomalies ?? []).map((r, i) => (
                  <tr key={i} className="bg-amber-50">
                    <td className="py-3 px-4 font-mono">{String(r.shift_number)}</td>
                    <td className="py-3 px-4 font-mono text-xs">{String(r.node_id)}</td>
                    <td className="py-3 px-4 font-mono">{String(r.total_volume_litres)}</td>
                    <td className="py-3 px-4 font-mono">{String(r.expected_cash)}</td>
                    <td className="py-3 px-4 font-mono">{String(r.actual_cash)}</td>
                    <td className="py-3 px-4 font-mono text-rose-600">{String(r.variance)}</td>
                    <td className="py-3 px-4 font-mono text-rose-600">{String(r.variance_pct)}%</td>
                  </tr>
                ))}
                {((anomalies as { anomalies?: unknown[] })?.anomalies ?? []).length === 0 && (
                  <tr><td colSpan={7} className="py-6 text-center text-slate-400">No anomalies detected.</td></tr>
                )}
              </tbody>
            </table>
          </div>
        </Card>
      )}

      {activeTab === "forecast" && (
        <Card className="space-y-4">
          <h3 className="text-base font-semibold text-slate-800">Demand Forecast — 7-Day Moving Average (ANL-04)</h3>
          <p className="text-xs text-amber-600">{(forecast as { advisory_note?: string })?.advisory_note}</p>
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm text-slate-700">
              <thead className="border-b border-slate-200 text-xs uppercase text-slate-500 bg-slate-50">
                <tr>
                  <th className="py-3 px-4">Node ID</th>
                  <th className="py-3 px-4">Days of Data</th>
                  <th className="py-3 px-4">Avg Daily (L)</th>
                  <th className="py-3 px-4">Forecast 7-Day (L)</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {((forecast as { forecasts?: Record<string, unknown>[] })?.forecasts ?? []).map((r, i) => (
                  <tr key={i} className="hover:bg-slate-50">
                    <td className="py-3 px-4 font-mono text-xs">{String(r.node_id)}</td>
                    <td className="py-3 px-4">{String(r.days_of_data)}</td>
                    <td className="py-3 px-4 font-mono">{String(r.avg_daily_volume_litres)}</td>
                    <td className="py-3 px-4 font-mono text-emerald-600">{String(r.forecast_next_7_days_litres)}</td>
                  </tr>
                ))}
                {((forecast as { forecasts?: unknown[] })?.forecasts ?? []).length === 0 && (
                  <tr><td colSpan={4} className="py-6 text-center text-slate-400">No forecast data available.</td></tr>
                )}
              </tbody>
            </table>
          </div>
        </Card>
      )}

      {activeTab === "margins" && (
        <Card className="space-y-4">
          <h3 className="text-base font-semibold text-slate-800">Margin Analytics — Active Price Build-Ups (ANL-05)</h3>
          <p className="text-xs text-amber-600">{(margins as { advisory_note?: string })?.advisory_note}</p>
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm text-slate-700">
              <thead className="border-b border-slate-200 text-xs uppercase text-slate-500 bg-slate-50">
                <tr>
                  <th className="py-3 px-4">Product</th>
                  <th className="py-3 px-4">Location Node</th>
                  <th className="py-3 px-4">Base Rate/L</th>
                  <th className="py-3 px-4">Freight/L</th>
                  <th className="py-3 px-4">Dealer Margin/L</th>
                  <th className="py-3 px-4">Gross Rate/L</th>
                  <th className="py-3 px-4">Effective From</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {((margins as { margin_rows?: Record<string, unknown>[] })?.margin_rows ?? []).map((r, i) => (
                  <tr key={i} className="hover:bg-slate-50">
                    <td className="py-3 px-4 font-mono text-xs">{String(r.product_id)}</td>
                    <td className="py-3 px-4 font-mono text-xs">{String(r.location_node_id)}</td>
                    <td className="py-3 px-4 font-mono">{String(r.base_rate_per_litre)}</td>
                    <td className="py-3 px-4 font-mono">{String(r.freight_rate_per_litre)}</td>
                    <td className="py-3 px-4 font-mono">{String(r.dealer_margin_per_litre)}</td>
                    <td className="py-3 px-4 font-mono text-emerald-600">{String(r.gross_rate_per_litre)}</td>
                    <td className="py-3 px-4 text-xs">{String(r.effective_from ?? "—")}</td>
                  </tr>
                ))}
                {((margins as { margin_rows?: unknown[] })?.margin_rows ?? []).length === 0 && (
                  <tr><td colSpan={7} className="py-6 text-center text-slate-400">No active price build-ups.</td></tr>
                )}
              </tbody>
            </table>
          </div>
        </Card>
      )}

      {activeTab === "scorecards" && (
        <Card className="space-y-4">
          <h3 className="text-base font-semibold text-slate-800">Dealer Scorecards (ANL-06)</h3>
          <p className="text-xs text-amber-600">{(scorecards as { scoring_note?: string })?.scoring_note}</p>
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm text-slate-700">
              <thead className="border-b border-slate-200 text-xs uppercase text-slate-500 bg-slate-50">
                <tr>
                  <th className="py-3 px-4">Partner</th>
                  <th className="py-3 px-4">Indents</th>
                  <th className="py-3 px-4">Volume (L)</th>
                  <th className="py-3 px-4">Expired Docs</th>
                  <th className="py-3 px-4">Compliance Score</th>
                  <th className="py-3 px-4">Volume Score</th>
                  <th className="py-3 px-4">Composite</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {((scorecards as { scorecards?: Record<string, unknown>[] })?.scorecards ?? []).map((r, i) => (
                  <tr key={i} className="hover:bg-slate-50">
                    <td className="py-3 px-4">{String(r.partner_name)}</td>
                    <td className="py-3 px-4">{String(r.total_indents)}</td>
                    <td className="py-3 px-4 font-mono">{String(r.total_volume_litres)}</td>
                    <td className="py-3 px-4 text-rose-600">{String(r.expired_compliance_docs)}</td>
                    <td className="py-3 px-4">{String(r.compliance_score)}</td>
                    <td className="py-3 px-4">{String(r.volume_score)}</td>
                    <td className="py-3 px-4 font-semibold text-emerald-600">{String(r.composite_score)}</td>
                  </tr>
                ))}
                {((scorecards as { scorecards?: unknown[] })?.scorecards ?? []).length === 0 && (
                  <tr><td colSpan={7} className="py-6 text-center text-slate-400">No dealer scorecards available.</td></tr>
                )}
              </tbody>
            </table>
          </div>
        </Card>
      )}

      {activeTab === "query" && (
        <Card className="space-y-6">
          <h3 className="text-base font-semibold text-slate-800">Natural-Language Query (ANL-07)</h3>
          <p className="text-xs text-slate-500">Keyword-intent router — no external AI. Results are advisory only (BR-24).</p>
          <form onSubmit={handleNlQuery} className="flex gap-3">
            <input
              type="text"
              value={nlQuestion}
              onChange={(e) => setNlQuestion(e.target.value)}
              placeholder="e.g. show me transit loss summary"
              className="flex-1 rounded bg-slate-50 border border-slate-300 px-3 py-2 text-sm text-slate-900 focus:outline-none focus:border-emerald-500"
            />
            <button
              type="submit"
              disabled={nlLoading}
              className="rounded bg-emerald-600 px-4 py-2 text-sm font-medium text-white hover:bg-emerald-500 disabled:opacity-50"
            >
              {nlLoading ? "Querying..." : "Query"}
            </button>
          </form>
          {nlResult && (
            <div className="space-y-2">
              <div className="flex items-center gap-2">
                <span className="text-xs text-slate-500">Detected intent:</span>
                <span className="rounded bg-emerald-100 px-2 py-0.5 text-xs font-mono text-emerald-700">
                  {String((nlResult as { detected_intent?: string }).detected_intent ?? "unknown")}
                </span>
              </div>
              <p className="text-xs text-amber-600">{String((nlResult as { advisory_note?: string }).advisory_note ?? "")}</p>
              <pre className="rounded bg-slate-900 p-4 text-xs text-slate-300 overflow-x-auto max-h-64">
                {JSON.stringify((nlResult as { result?: unknown }).result, null, 2)}
              </pre>
            </div>
          )}
        </Card>
      )}

      {activeTab === "reports" && (
        <Card className="space-y-4">
          <h3 className="text-base font-semibold text-slate-800">Report Builder (ANL-08)</h3>
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
            {((reports as { available_reports?: { name: string; description: string; parameters: string[] }[] })?.available_reports ?? []).map((r) => (
              <div key={r.name} className="rounded-lg border border-slate-200 p-4 space-y-2 hover:border-emerald-400 transition-colors">
                <p className="font-mono text-sm font-semibold text-emerald-600">{r.name}</p>
                <p className="text-xs text-slate-500">{r.description}</p>
                {r.parameters.length > 0 && (
                  <p className="text-xs text-slate-400">Params: {r.parameters.join(", ")}</p>
                )}
              </div>
            ))}
          </div>
        </Card>
      )}
    </div>
  );
}
