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
import {
  api,
  TerminalLoadingResponse,
  TankerTripOrderResponse,
  CustodyTransferResponse,
  TransitLossResponse,
} from "@/lib/api";
import { useAuth } from "@/contexts/AuthContext";

type TabKey = "loadings" | "trips" | "custody" | "losses";

export default function LogisticsPage() {
  return (
    <ProtectedRoute workspace="logistics">
      <WorkspaceShell title="Supply & Logistics Operations">
        <LogisticsDashboard />
      </WorkspaceShell>
    </ProtectedRoute>
  );
}

function LogisticsDashboard() {
  const { accessToken, isAuthenticated, hasPermission } = useAuth();
  const canManage = hasPermission("logistics:manage");
  const canDispatch = hasPermission("logistics:dispatch");
  const canReceive = hasPermission("logistics:receive");

  const [activeTab, setActiveTab] = useState<TabKey>("loadings");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [actionMsg, setActionMsg] = useState<string | null>(null);

  const [loadings, setLoadings] = useState<TerminalLoadingResponse[]>([]);
  const [trips, setTrips] = useState<TankerTripOrderResponse[]>([]);
  const [custodyRecords, setCustodyRecords] = useState<CustodyTransferResponse[]>([]);
  const [transitLosses, setTransitLosses] = useState<TransitLossResponse[]>([]);

  // Form states
  // 1. Create Loading
  const [loadNum, setLoadNum] = useState(`TL-${Math.floor(1000 + Math.random() * 9000)}`);
  const [loadVeh, setLoadVeh] = useState("KA-01-AB-1234");
  const [loadDriver, setLoadDriver] = useState("Ramesh Kumar");
  const [loadQty, setLoadQty] = useState("24.0");
  const [loadDensity, setLoadDensity] = useState("0.8325");
  const [loadSeal, setLoadSeal] = useState(`SEAL-${Math.floor(100000 + Math.random() * 900000)}`);

  // 2. Create Trip
  const [selectedLoadId, setSelectedLoadId] = useState("");
  const [tripNum, setTripNum] = useState(`TRIP-${Math.floor(1000 + Math.random() * 9000)}`);
  const [tripPlannedQty, setTripPlannedQty] = useState("24.0");
  const [tripOrigin, setTripOrigin] = useState("Central Coastal Terminal");
  const [tripDest, setTripDest] = useState("Highway Retail Station 101");

  // 3. Custody Transfer
  const [selectedTripId, setSelectedTripId] = useState("");
  const [transferNum, setTransferNum] = useState(`CT-${Math.floor(1000 + Math.random() * 9000)}`);
  const [receivedQty, setReceivedQty] = useState("23.95");
  const [recDensity, setRecDensity] = useState("0.8320");
  const [recTemp, setRecTemp] = useState("29.5");
  const [sealIntact, setSealIntact] = useState(true);
  const [transferOutcome, setTransferOutcome] = useState("ACCEPTED");

  // 4. Loss Note
  const [selectedLossId, setSelectedLossId] = useState("");
  const [investigationNote, setInvestigationNote] = useState("");

  const refreshData = useCallback(async () => {
    if (!accessToken) return;
    try {
      setLoading(true);
      setError(null);
      const [ldList, trList, ctList, tlList] = await Promise.all([
        api.logistics.listLoadings(accessToken),
        api.logistics.listTrips(accessToken),
        api.logistics.listCustody(accessToken),
        api.logistics.listTransitLosses(accessToken),
      ]);
      setLoadings(ldList);
      setTrips(trList);
      setCustodyRecords(ctList);
      setTransitLosses(tlList);

      if (ldList.length > 0 && !selectedLoadId) {
        setSelectedLoadId(ldList[0].id);
      }
      if (trList.length > 0 && !selectedTripId) {
        setSelectedTripId(trList[0].id);
      }
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to load logistics data");
    } finally {
      setLoading(false);
    }
  }, [accessToken, selectedLoadId, selectedTripId]);

  useEffect(() => {
    if (isAuthenticated) {
      refreshData();
    }
  }, [isAuthenticated, refreshData]);

  // Actions
  const handleCreateLoading = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!accessToken) return;
    try {
      setActionMsg(null);
      await api.logistics.createLoading(accessToken, {
        loading_number: loadNum,
        terminal_node_id: "b0000000-0000-0000-0000-000000000001",
        product_id: "d0000000-0000-0000-0000-000000000001",
        loaded_qty_kl: parseFloat(loadQty) || 20.0,
        density_at_loading: parseFloat(loadDensity) || 0.8325,
        vehicle_number: loadVeh,
        driver_name: loadDriver,
        loading_date: new Date().toISOString(),
        seal_number: loadSeal,
      });
      setActionMsg(`✓ Terminal Loading ${loadNum} registered successfully.`);
      setLoadNum(`TL-${Math.floor(1000 + Math.random() * 9000)}`);
      await refreshData();
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to create terminal loading");
    }
  };

  const handleCreateTrip = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!accessToken || !selectedLoadId) return;
    try {
      setActionMsg(null);
      await api.logistics.createTrip(accessToken, {
        trip_number: tripNum,
        loading_id: selectedLoadId,
        destination_node_id: "b0000000-0000-0000-0000-000000000001",
        planned_qty_kl: parseFloat(tripPlannedQty) || 20.0,
        origin_location: tripOrigin,
        destination_location: tripDest,
        estimated_arrival: new Date(Date.now() + 4 * 3600000).toISOString(),
      });
      setActionMsg(`✓ Trip Order ${tripNum} planned successfully.`);
      setTripNum(`TRIP-${Math.floor(1000 + Math.random() * 9000)}`);
      await refreshData();
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to create trip order");
    }
  };

  const handleDispatchTrip = async (tripId: string, plannedQty: number) => {
    if (!accessToken) return;
    try {
      setActionMsg(null);
      await api.logistics.dispatchTrip(accessToken, tripId, {
        dispatched_qty_kl: plannedQty,
        actual_departure: new Date().toISOString(),
        dispatch_notes: "Tanker departed terminal gantry. Seals verified intact.",
      });
      setActionMsg(`✓ Trip ${tripId.slice(0, 8)} dispatched.`);
      await refreshData();
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to dispatch trip");
    }
  };

  const handleTripStatus = async (tripId: string, status: string) => {
    if (!accessToken) return;
    try {
      setActionMsg(null);
      await api.logistics.updateTripStatus(accessToken, tripId, { status });
      setActionMsg(`✓ Trip status updated to ${status}.`);
      await refreshData();
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to update trip status");
    }
  };

  const handleCreateCustody = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!accessToken || !selectedTripId) return;
    try {
      setActionMsg(null);
      await api.logistics.createCustody(accessToken, {
        transfer_number: transferNum,
        trip_id: selectedTripId,
        receiving_node_id: "b0000000-0000-0000-0000-000000000001",
        received_qty_kl: parseFloat(receivedQty) || 20.0,
        density_at_receipt: parseFloat(recDensity) || 0.8320,
        temperature_celsius: parseFloat(recTemp) || 29.5,
        outcome: transferOutcome,
        received_by: "a0000000-0000-0000-0000-000000000001",
        transfer_date: new Date().toISOString(),
        seal_intact: sealIntact,
      });
      setActionMsg(`✓ Custody handover ${transferNum} recorded. Transit loss automatically reconciled.`);
      setTransferNum(`CT-${Math.floor(1000 + Math.random() * 9000)}`);
      await refreshData();
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to record custody transfer");
    }
  };

  const handleUpdateLossNotes = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!accessToken || !selectedLossId) return;
    try {
      setActionMsg(null);
      await api.logistics.updateLossNotes(accessToken, selectedLossId, investigationNote);
      setActionMsg("✓ Transit loss investigation notes saved.");
      setInvestigationNote("");
      await refreshData();
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to update notes");
    }
  };

  if (loading && loadings.length === 0) {
    return <LoadingState message="Loading logistics & fleet telemetry..." />;
  }

  const excessLossCount = transitLosses.filter((l) => l.is_excess).length;
  const inTransitCount = trips.filter((t) => t.status === "IN_TRANSIT" || t.status === "DISPATCHED").length;
  const deliveredCount = trips.filter((t) => t.status === "DELIVERED").length;

  return (
    <div className="space-y-6">
      {/* KPI Stats */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <StatCard
          label="Terminal Loadings"
          value={loadings.length}
          unit="orders"
        />
        <StatCard
          label="In-Transit Tankers"
          value={inTransitCount}
          unit="active"
          trend="neutral"
        />
        <StatCard
          label="Completed Deliveries"
          value={deliveredCount}
          unit="transferred"
          trend="up"
        />
        <StatCard
          label="Excess Loss Alerts"
          value={excessLossCount}
          unit="incidents"
          trend={excessLossCount > 0 ? "down" : "neutral"}
        />
      </div>

      {actionMsg && (
        <div className="rounded-md bg-emerald-500/10 border border-emerald-500/20 p-4 text-emerald-400 text-sm">
          {actionMsg}
        </div>
      )}
      {error && <ErrorState message={error} />}

      {/* Tabs */}
      <div className="border-b border-slate-800">
        <nav className="-mb-px flex space-x-8" aria-label="Tabs">
          {[
            { key: "loadings", label: "Terminal Loadings" },
            { key: "trips", label: "Tanker Trips & Dispatch" },
            { key: "custody", label: "Station Custody Transfer" },
            { key: "losses", label: "Transit Loss Monitor" },
          ].map((tab) => (
            <button
              key={tab.key}
              onClick={() => setActiveTab(tab.key as TabKey)}
              className={`whitespace-nowrap py-4 px-1 border-b-2 font-medium text-sm transition-colors ${
                activeTab === tab.key
                  ? "border-emerald-500 text-emerald-400"
                  : "border-transparent text-slate-400 hover:text-slate-200 hover:border-slate-700"
              }`}
            >
              {tab.label}
              {tab.key === "losses" && excessLossCount > 0 && (
                <span className="ml-2 rounded-full bg-rose-500/20 px-2 py-0.5 text-xs font-semibold text-rose-400 border border-rose-500/30">
                  {excessLossCount} Alert
                </span>
              )}
            </button>
          ))}
        </nav>
      </div>

      {/* Tab 1: Terminal Loadings */}
      {activeTab === "loadings" && (
        <div className="space-y-6">
          {canManage && (
            <Card className="space-y-4">
              <h3 className="text-base font-semibold text-slate-800">Register Terminal Loading</h3>
              <form onSubmit={handleCreateLoading} className="grid grid-cols-1 sm:grid-cols-3 gap-4">
                <div>
                  <label className="block text-xs font-medium text-slate-600 mb-1">Loading Number</label>
                  <input
                    type="text"
                    value={loadNum}
                    onChange={(e) => setLoadNum(e.target.value)}
                    required
                    className="w-full rounded bg-slate-50 border border-slate-300 px-3 py-1.5 text-sm text-slate-900 focus:outline-none focus:border-emerald-500"
                  />
                </div>
                <div>
                  <label className="block text-xs font-medium text-slate-600 mb-1">Vehicle Number</label>
                  <input
                    type="text"
                    value={loadVeh}
                    onChange={(e) => setLoadVeh(e.target.value)}
                    required
                    className="w-full rounded bg-slate-50 border border-slate-300 px-3 py-1.5 text-sm text-slate-900 focus:outline-none focus:border-emerald-500"
                  />
                </div>
                <div>
                  <label className="block text-xs font-medium text-slate-600 mb-1">Driver Name</label>
                  <input
                    type="text"
                    value={loadDriver}
                    onChange={(e) => setLoadDriver(e.target.value)}
                    required
                    className="w-full rounded bg-slate-50 border border-slate-300 px-3 py-1.5 text-sm text-slate-900 focus:outline-none focus:border-emerald-500"
                  />
                </div>
                <div>
                  <label className="block text-xs font-medium text-slate-600 mb-1">Loaded Qty (KL)</label>
                  <input
                    type="number"
                    step="0.1"
                    value={loadQty}
                    onChange={(e) => setLoadQty(e.target.value)}
                    required
                    className="w-full rounded bg-slate-50 border border-slate-300 px-3 py-1.5 text-sm text-slate-900 focus:outline-none focus:border-emerald-500"
                  />
                </div>
                <div>
                  <label className="block text-xs font-medium text-slate-600 mb-1">Density (kg/L)</label>
                  <input
                    type="number"
                    step="0.0001"
                    value={loadDensity}
                    onChange={(e) => setLoadDensity(e.target.value)}
                    className="w-full rounded bg-slate-50 border border-slate-300 px-3 py-1.5 text-sm text-slate-900 focus:outline-none focus:border-emerald-500"
                  />
                </div>
                <div>
                  <label className="block text-xs font-medium text-slate-600 mb-1">Seal Number</label>
                  <input
                    type="text"
                    value={loadSeal}
                    onChange={(e) => setLoadSeal(e.target.value)}
                    className="w-full rounded bg-slate-50 border border-slate-300 px-3 py-1.5 text-sm text-slate-900 focus:outline-none focus:border-emerald-500"
                  />
                </div>
                <div className="sm:col-span-3 flex justify-end">
                  <button
                    type="submit"
                    className="rounded bg-emerald-600 px-4 py-2 text-sm font-medium text-white hover:bg-emerald-500"
                  >
                    Authorize & Record Loading
                  </button>
                </div>
              </form>
            </Card>
          )}

          <Card className="space-y-4">
            <h3 className="text-base font-semibold text-slate-800">Terminal Loading Ledger</h3>
            <div className="overflow-x-auto">
              <table className="w-full text-left text-sm text-slate-700">
                <thead className="border-b border-slate-200 text-xs uppercase text-slate-500 bg-slate-50">
                  <tr>
                    <th className="py-3 px-4">Loading No</th>
                    <th className="py-3 px-4">Vehicle</th>
                    <th className="py-3 px-4">Driver</th>
                    <th className="py-3 px-4">Quantity (KL)</th>
                    <th className="py-3 px-4">Density</th>
                    <th className="py-3 px-4">Seal No</th>
                    <th className="py-3 px-4">Status</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {loadings.map((ld) => (
                    <tr key={ld.id} className="hover:bg-slate-50">
                      <td className="py-3 px-4 font-mono text-emerald-600 font-semibold">{ld.loading_number}</td>
                      <td className="py-3 px-4">{ld.vehicle_number}</td>
                      <td className="py-3 px-4">{ld.driver_name}</td>
                      <td className="py-3 px-4 font-mono font-medium">{ld.loaded_qty_kl} KL</td>
                      <td className="py-3 px-4">{ld.density_at_loading ?? "—"}</td>
                      <td className="py-3 px-4 font-mono text-xs">{ld.seal_number ?? "—"}</td>
                      <td className="py-3 px-4">
                        <Badge
                          variant={
                            ld.status === "COMPLETED"
                              ? "success"
                              : ld.status === "IN_PROGRESS"
                              ? "warning"
                              : "default"
                          }
                        >
                          {ld.status}
                        </Badge>
                      </td>
                    </tr>
                  ))}
                  {loadings.length === 0 && (
                    <tr>
                      <td colSpan={7} className="py-6 text-center text-slate-400">
                        No terminal loadings recorded.
                      </td>
                    </tr>
                  )}
                </tbody>
              </table>
            </div>
          </Card>
        </div>
      )}

      {/* Tab 2: Tanker Trips & Dispatch */}
      {activeTab === "trips" && (
        <div className="space-y-6">
          {canDispatch && (
            <Card className="space-y-4">
              <h3 className="text-base font-semibold text-slate-800">Schedule Tanker Trip Order</h3>
              <form onSubmit={handleCreateTrip} className="grid grid-cols-1 sm:grid-cols-3 gap-4">
                <div>
                  <label className="block text-xs font-medium text-slate-600 mb-1">Trip Number</label>
                  <input
                    type="text"
                    value={tripNum}
                    onChange={(e) => setTripNum(e.target.value)}
                    required
                    className="w-full rounded bg-slate-50 border border-slate-300 px-3 py-1.5 text-sm text-slate-900 focus:outline-none focus:border-emerald-500"
                  />
                </div>
                <div>
                  <label className="block text-xs font-medium text-slate-600 mb-1">Source Loading</label>
                  <select
                    value={selectedLoadId}
                    onChange={(e) => setSelectedLoadId(e.target.value)}
                    className="w-full rounded bg-slate-50 border border-slate-300 px-3 py-1.5 text-sm text-slate-900 focus:outline-none focus:border-emerald-500"
                  >
                    {loadings.map((l) => (
                      <option key={l.id} value={l.id}>
                        {l.loading_number} ({l.vehicle_number} - {l.loaded_qty_kl} KL)
                      </option>
                    ))}
                  </select>
                </div>
                <div>
                  <label className="block text-xs font-medium text-slate-600 mb-1">Planned Qty (KL)</label>
                  <input
                    type="number"
                    step="0.1"
                    value={tripPlannedQty}
                    onChange={(e) => setTripPlannedQty(e.target.value)}
                    required
                    className="w-full rounded bg-slate-50 border border-slate-300 px-3 py-1.5 text-sm text-slate-900 focus:outline-none focus:border-emerald-500"
                  />
                </div>
                <div>
                  <label className="block text-xs font-medium text-slate-600 mb-1">Origin Terminal</label>
                  <input
                    type="text"
                    value={tripOrigin}
                    onChange={(e) => setTripOrigin(e.target.value)}
                    className="w-full rounded bg-slate-50 border border-slate-300 px-3 py-1.5 text-sm text-slate-900 focus:outline-none focus:border-emerald-500"
                  />
                </div>
                <div className="sm:col-span-2">
                  <label className="block text-xs font-medium text-slate-600 mb-1">Destination Station</label>
                  <input
                    type="text"
                    value={tripDest}
                    onChange={(e) => setTripDest(e.target.value)}
                    className="w-full rounded bg-slate-50 border border-slate-300 px-3 py-1.5 text-sm text-slate-900 focus:outline-none focus:border-emerald-500"
                  />
                </div>
                <div className="sm:col-span-3 flex justify-end">
                  <button
                    type="submit"
                    className="rounded bg-emerald-600 px-4 py-2 text-sm font-medium text-white hover:bg-emerald-500"
                  >
                    Plan Trip Order
                  </button>
                </div>
              </form>
            </Card>
          )}

          <Card className="space-y-4">
            <h3 className="text-base font-semibold text-slate-800">Active & Completed Trips</h3>
            <div className="overflow-x-auto">
              <table className="w-full text-left text-sm text-slate-700">
                <thead className="border-b border-slate-200 text-xs uppercase text-slate-500 bg-slate-50">
                  <tr>
                    <th className="py-3 px-4">Trip No</th>
                    <th className="py-3 px-4">Origin & Destination</th>
                    <th className="py-3 px-4">Planned KL</th>
                    <th className="py-3 px-4">Dispatched KL</th>
                    <th className="py-3 px-4">Status</th>
                    <th className="py-3 px-4 text-right">Actions</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {trips.map((tr) => (
                    <tr key={tr.id} className="hover:bg-slate-50">
                      <td className="py-3 px-4 font-mono font-semibold text-emerald-600">{tr.trip_number}</td>
                      <td className="py-3 px-4">
                        <div className="text-slate-900 font-medium">{tr.destination_location ?? "Retail Station"}</div>
                        <div className="text-xs text-slate-500">from {tr.origin_location ?? "Terminal"}</div>
                      </td>
                      <td className="py-3 px-4 font-mono">{tr.planned_qty_kl} KL</td>
                      <td className="py-3 px-4 font-mono">{tr.dispatched_qty_kl ? `${tr.dispatched_qty_kl} KL` : "—"}</td>
                      <td className="py-3 px-4">
                        <Badge
                          variant={
                            tr.status === "DELIVERED"
                              ? "success"
                              : tr.status === "IN_TRANSIT"
                              ? "warning"
                              : tr.status === "DISPATCHED"
                              ? "info"
                              : "default"
                          }
                        >
                          {tr.status}
                        </Badge>
                      </td>
                      <td className="py-3 px-4 text-right space-x-2">
                        {tr.status === "PLANNED" && canDispatch && (
                          <button
                            onClick={() => handleDispatchTrip(tr.id, tr.planned_qty_kl)}
                            className="rounded bg-sky-600 px-2.5 py-1 text-xs font-semibold text-white hover:bg-sky-500"
                          >
                            Dispatch
                          </button>
                        )}
                        {tr.status === "DISPATCHED" && (
                          <button
                            onClick={() => handleTripStatus(tr.id, "IN_TRANSIT")}
                            className="rounded bg-amber-600 px-2.5 py-1 text-xs font-semibold text-white hover:bg-amber-500"
                          >
                            Mark In-Transit
                          </button>
                        )}
                      </td>
                    </tr>
                  ))}
                  {trips.length === 0 && (
                    <tr>
                      <td colSpan={6} className="py-6 text-center text-slate-400">
                        No trip orders scheduled.
                      </td>
                    </tr>
                  )}
                </tbody>
              </table>
            </div>
          </Card>
        </div>
      )}

      {/* Tab 3: Station Custody Transfer */}
      {activeTab === "custody" && (
        <div className="space-y-6">
          {canReceive && (
            <Card className="space-y-4">
              <h3 className="text-base font-semibold text-slate-800">Station Arrival & Custody Handover</h3>
              <form onSubmit={handleCreateCustody} className="grid grid-cols-1 sm:grid-cols-3 gap-4">
                <div>
                  <label className="block text-xs font-medium text-slate-600 mb-1">Transfer Number</label>
                  <input
                    type="text"
                    value={transferNum}
                    onChange={(e) => setTransferNum(e.target.value)}
                    required
                    className="w-full rounded bg-slate-50 border border-slate-300 px-3 py-1.5 text-sm text-slate-900 focus:outline-none focus:border-emerald-500"
                  />
                </div>
                <div>
                  <label className="block text-xs font-medium text-slate-600 mb-1">Select Incoming Trip</label>
                  <select
                    value={selectedTripId}
                    onChange={(e) => setSelectedTripId(e.target.value)}
                    className="w-full rounded bg-slate-50 border border-slate-300 px-3 py-1.5 text-sm text-slate-900 focus:outline-none focus:border-emerald-500"
                  >
                    {trips
                      .filter((t) => t.status !== "DELIVERED")
                      .map((t) => (
                        <option key={t.id} value={t.id}>
                          {t.trip_number} ({t.status} - {t.planned_qty_kl} KL)
                        </option>
                      ))}
                  </select>
                </div>
                <div>
                  <label className="block text-xs font-medium text-slate-600 mb-1">Received Dip Qty (KL)</label>
                  <input
                    type="number"
                    step="0.01"
                    value={receivedQty}
                    onChange={(e) => setReceivedQty(e.target.value)}
                    required
                    className="w-full rounded bg-slate-50 border border-slate-300 px-3 py-1.5 text-sm text-slate-900 focus:outline-none focus:border-emerald-500"
                  />
                </div>
                <div>
                  <label className="block text-xs font-medium text-slate-600 mb-1">Density at Receipt</label>
                  <input
                    type="number"
                    step="0.0001"
                    value={recDensity}
                    onChange={(e) => setRecDensity(e.target.value)}
                    className="w-full rounded bg-slate-50 border border-slate-300 px-3 py-1.5 text-sm text-slate-900 focus:outline-none focus:border-emerald-500"
                  />
                </div>
                <div>
                  <label className="block text-xs font-medium text-slate-600 mb-1">Temperature (°C)</label>
                  <input
                    type="number"
                    step="0.1"
                    value={recTemp}
                    onChange={(e) => setRecTemp(e.target.value)}
                    className="w-full rounded bg-slate-50 border border-slate-300 px-3 py-1.5 text-sm text-slate-900 focus:outline-none focus:border-emerald-500"
                  />
                </div>
                <div>
                  <label className="block text-xs font-medium text-slate-600 mb-1">Handover Outcome</label>
                  <select
                    value={transferOutcome}
                    onChange={(e) => setTransferOutcome(e.target.value)}
                    className="w-full rounded bg-slate-50 border border-slate-300 px-3 py-1.5 text-sm text-slate-900 focus:outline-none focus:border-emerald-500"
                  >
                    <option value="ACCEPTED">ACCEPTED</option>
                    <option value="PARTIAL">PARTIAL</option>
                    <option value="REJECTED">REJECTED</option>
                  </select>
                </div>
                <div className="flex items-center space-x-2 pt-5">
                  <input
                    type="checkbox"
                    id="sealIntact"
                    checked={sealIntact}
                    onChange={(e) => setSealIntact(e.target.checked)}
                    className="h-4 w-4 rounded border-slate-300 bg-slate-50 text-emerald-600 focus:ring-emerald-500"
                  />
                  <label htmlFor="sealIntact" className="text-sm font-medium text-slate-700">
                    Security Seal Intact & Verified
                  </label>
                </div>
                <div className="sm:col-span-2 flex justify-end pt-4">
                  <button
                    type="submit"
                    className="rounded bg-emerald-600 px-4 py-2 text-sm font-medium text-white hover:bg-emerald-500"
                  >
                    Confirm Custody Handover & Reconcile Loss
                  </button>
                </div>
              </form>
            </Card>
          )}

          <Card className="space-y-4">
            <h3 className="text-base font-semibold text-slate-800">Custody Transfer Receipts</h3>
            <div className="overflow-x-auto">
              <table className="w-full text-left text-sm text-slate-700">
                <thead className="border-b border-slate-200 text-xs uppercase text-slate-500 bg-slate-50">
                  <tr>
                    <th className="py-3 px-4">Transfer No</th>
                    <th className="py-3 px-4">Received Qty</th>
                    <th className="py-3 px-4">Density</th>
                    <th className="py-3 px-4">Temp (°C)</th>
                    <th className="py-3 px-4">Seal Status</th>
                    <th className="py-3 px-4">Outcome</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {custodyRecords.map((ct) => (
                    <tr key={ct.id} className="hover:bg-slate-50">
                      <td className="py-3 px-4 font-mono font-semibold text-emerald-600">{ct.transfer_number}</td>
                      <td className="py-3 px-4 font-mono font-bold text-slate-900">{ct.received_qty_kl} KL</td>
                      <td className="py-3 px-4">{ct.density_at_receipt ?? "—"}</td>
                      <td className="py-3 px-4">{ct.temperature_celsius ? `${ct.temperature_celsius} °C` : "—"}</td>
                      <td className="py-3 px-4">
                        <span
                          className={`inline-flex items-center px-2 py-0.5 rounded text-xs font-medium ${
                            ct.seal_intact ? "bg-emerald-100 text-emerald-700" : "bg-rose-100 text-rose-700"
                          }`}
                        >
                          {ct.seal_intact ? "✓ Verified Intact" : "⚠ Seal Tampered"}
                        </span>
                      </td>
                      <td className="py-3 px-4">
                        <Badge
                          variant={
                            ct.outcome === "ACCEPTED"
                              ? "success"
                              : ct.outcome === "PARTIAL"
                              ? "warning"
                              : "danger"
                          }
                        >
                          {ct.outcome}
                        </Badge>
                      </td>
                    </tr>
                  ))}
                  {custodyRecords.length === 0 && (
                    <tr>
                      <td colSpan={6} className="py-6 text-center text-slate-400">
                        No custody transfers recorded yet.
                      </td>
                    </tr>
                  )}
                </tbody>
              </table>
            </div>
          </Card>
        </div>
      )}

      {/* Tab 4: Transit Loss Monitor */}
      {activeTab === "losses" && (
        <div className="space-y-6">
          <Card className="space-y-4">
            <h3 className="text-base font-semibold text-slate-800">Transit Loss & Mass Balance Reconciliation (PESO 0.5% Norm)</h3>
            <div className="overflow-x-auto">
              <table className="w-full text-left text-sm text-slate-700">
                <thead className="border-b border-slate-200 text-xs uppercase text-slate-500 bg-slate-50">
                  <tr>
                    <th className="py-3 px-4">Loaded Qty</th>
                    <th className="py-3 px-4">Received Qty</th>
                    <th className="py-3 px-4">Loss (KL)</th>
                    <th className="py-3 px-4">Loss %</th>
                    <th className="py-3 px-4">Allowable Limit</th>
                    <th className="py-3 px-4">Compliance Status</th>
                    <th className="py-3 px-4">Investigation Notes</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {transitLosses.map((loss) => (
                    <tr
                      key={loss.id}
                      className={loss.is_excess ? "bg-rose-50 hover:bg-rose-100/50" : "hover:bg-slate-50"}
                    >
                      <td className="py-3 px-4 font-mono">{loss.loaded_qty_kl} KL</td>
                      <td className="py-3 px-4 font-mono font-medium text-slate-900">{loss.received_qty_kl} KL</td>
                      <td className="py-3 px-4 font-mono font-bold text-amber-600">
                        {loss.loss_qty_kl} KL ({Math.round(loss.loss_qty_kl * 1000)} L)
                      </td>
                      <td className="py-3 px-4 font-mono">{loss.loss_pct}%</td>
                      <td className="py-3 px-4 text-xs text-slate-500">{loss.allowable_loss_pct}% PESO max</td>
                      <td className="py-3 px-4">
                        <Badge variant={loss.is_excess ? "danger" : "success"}>
                          {loss.is_excess ? "⚠ EXCESS LOSS" : "✓ NORMAL TOLERANCE"}
                        </Badge>
                      </td>
                      <td className="py-3 px-4 text-xs text-slate-700">
                        {loss.investigation_notes ? (
                          <span>{loss.investigation_notes}</span>
                        ) : (
                          <span className="text-slate-400 italic">Within standard tolerance.</span>
                        )}
                      </td>
                    </tr>
                  ))}
                  {transitLosses.length === 0 && (
                    <tr>
                      <td colSpan={7} className="py-6 text-center text-slate-400">
                        No transit losses calculated.
                      </td>
                    </tr>
                  )}
                </tbody>
              </table>
            </div>
          </Card>

          {canManage && excessLossCount > 0 && (
            <Card className="space-y-4">
              <h3 className="text-base font-semibold text-slate-800">Update Shortage Investigation Notes</h3>
              <form onSubmit={handleUpdateLossNotes} className="space-y-4">
                <div>
                  <label className="block text-xs font-medium text-slate-600 mb-1">Select Discrepancy Record</label>
                  <select
                    value={selectedLossId}
                    onChange={(e) => setSelectedLossId(e.target.value)}
                    className="w-full rounded bg-slate-50 border border-slate-300 px-3 py-1.5 text-sm text-slate-900 focus:outline-none focus:border-emerald-500"
                  >
                    <option value="">-- Choose Excess Loss Incident --</option>
                    {transitLosses
                      .filter((l) => l.is_excess)
                      .map((l) => (
                        <option key={l.id} value={l.id}>
                          Loss {l.loss_qty_kl} KL ({l.loss_pct}%) - Custody Ref {l.custody_id.slice(0, 8)}
                        </option>
                      ))}
                  </select>
                </div>
                <div>
                  <label className="block text-xs font-medium text-slate-600 mb-1">Investigation & Root-Cause Notes</label>
                  <textarea
                    rows={3}
                    value={investigationNote}
                    onChange={(e) => setInvestigationNote(e.target.value)}
                    placeholder="Document root cause (e.g. calibration discrepancy, transporter shortage claim raised, valve leakage)..."
                    className="w-full rounded bg-slate-50 border border-slate-300 px-3 py-1.5 text-sm text-slate-900 focus:outline-none focus:border-emerald-500"
                  />
                </div>
                <div className="flex justify-end">
                  <button
                    type="submit"
                    disabled={!selectedLossId}
                    className="rounded bg-rose-600 px-4 py-2 text-sm font-medium text-white hover:bg-rose-500 disabled:opacity-50"
                  >
                    Save Incident Investigation Record
                  </button>
                </div>
              </form>
            </Card>
          )}
        </div>
      )}
    </div>
  );
}
