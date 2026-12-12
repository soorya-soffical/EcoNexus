import { useEffect, useState } from "react";
import { Activity, Server, Thermometer } from "lucide-react";
import { SimulatedDataBadge } from "../components/layout/SimulatedDataBadge";
import { useAuth } from "../context/AuthContext";
import { apiFetch } from "../services/api";
import type { Facility, FacilityTelemetryResponse } from "../types/datacenter";

export function DataCenterPage() {
  const { getIdToken } = useAuth();
  const [facilities, setFacilities] = useState<Facility[]>([]);
  const [selectedId, setSelectedId] = useState<number | null>(null);
  const [details, setDetails] = useState<FacilityTelemetryResponse | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    async function loadFacilities() {
      try {
        const token = await getIdToken();
        const data = await apiFetch<{ facilities: Facility[] }>(
          "/api/datacenter/facilities",
          {},
          token
        );
        if (active) {
          setFacilities(data.facilities);
          if (data.facilities.length > 0) {
            setSelectedId(data.facilities[0].id);
          }
        }
      } catch (err) {
        if (active) setError(err instanceof Error ? err.message : "Failed to load facilities");
      }
    }
    loadFacilities();
    return () => {
      active = false;
    };
  }, [getIdToken]);

  useEffect(() => {
    if (selectedId === null) return;
    let active = true;
    async function loadTelemetry() {
      try {
        const token = await getIdToken();
        const data = await apiFetch<FacilityTelemetryResponse>(
          `/api/datacenter/facilities/${selectedId}/telemetry?limit=12`,
          {},
          token
        );
        if (active) setDetails(data);
      } catch (err) {
        if (active) setError(err instanceof Error ? err.message : "Failed to load telemetry");
      }
    }
    loadTelemetry();
    return () => {
      active = false;
    };
  }, [getIdToken, selectedId]);

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <div className="flex items-center gap-3">
            <h1 className="text-2xl font-bold text-ink">
              Simulated Data Center Operations
            </h1>
            <SimulatedDataBadge label="All Records Simulated" />
          </div>
          <p className="text-sm text-mutedInk mt-1">
            SQLite operational telemetry separated from the sustainability knowledge base.
          </p>
        </div>

        <div className="flex gap-2 flex-wrap">
          {facilities.map((f) => (
            <button
              key={f.id}
              onClick={() => setSelectedId(f.id)}
              className={`px-3.5 py-2 rounded-xl text-xs font-medium border transition-colors ${
                selectedId === f.id
                  ? "bg-softMint text-deepOcean border-seafoam"
                  : "bg-card text-mutedInk border-borderSubtle hover:text-ink"
              }`}
            >
              {f.code}
            </button>
          ))}
        </div>
      </div>

      {error && (
        <div className="p-4 rounded-2xl bg-red-50 border border-red-200 text-sm text-red-700">
          {error}
        </div>
      )}

      {details && (
        <>
          <div className="bg-card border border-borderSubtle rounded-2xl p-5 shadow-soft flex flex-wrap justify-between gap-4">
            <div>
              <div className="text-lg font-semibold text-ink">
                {details.facility.name} ({details.facility.code})
              </div>
              <div className="text-xs text-mutedInk mt-1">
                {details.facility.region} · {details.facility.climate_zone} ·{" "}
                {details.facility.cooling_type}
              </div>
            </div>
            <div className="text-right">
              <div className="text-xs text-mutedInk">Rated Capacity</div>
              <div className="text-lg font-bold text-successGreen">
                {details.facility.total_capacity_kw.toLocaleString()} kW
              </div>
            </div>
          </div>

          <div className="bg-card border border-borderSubtle rounded-2xl p-5 shadow-soft">
            <div className="flex items-center justify-between mb-4">
              <h2 className="text-sm font-semibold text-ink flex items-center gap-2">
                <Thermometer className="h-4 w-4 text-ocean" />
                Recent Hourly Telemetry (Latest 12h)
              </h2>
              <SimulatedDataBadge label="Simulated" />
            </div>
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead className="text-mutedInk border-b border-borderSubtle">
                  <tr>
                    <th className="py-2 pr-4">Timestamp (UTC)</th>
                    <th className="py-2 pr-4">IT Load</th>
                    <th className="py-2 pr-4">PUE</th>
                    <th className="py-2 pr-4">WUE</th>
                    <th className="py-2 pr-4">Scope 2</th>
                    <th className="py-2 pr-4">Cooling COP</th>
                    <th className="py-2 pr-4">Heat Recovered</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-borderSubtle text-ink">
                  {details.telemetry.map((t) => (
                    <tr key={t.id}>
                      <td className="py-2.5 pr-4 font-mono text-mutedInk">
                        {t.recorded_at.slice(0, 16).replace("T", " ")}
                      </td>
                      <td className="py-2.5 pr-4">{t.it_load_kwh} kWh</td>
                      <td className="py-2.5 pr-4 font-semibold text-successGreen">{t.pue}</td>
                      <td className="py-2.5 pr-4">{t.wue_l_per_kwh} L/kWh</td>
                      <td className="py-2.5 pr-4">{t.scope2_emissions_kgco2} kg</td>
                      <td className="py-2.5 pr-4">{t.cooling_cop}</td>
                      <td className="py-2.5 pr-4 text-ocean font-medium">
                        {t.heat_recovered_kwh_th} kWh_th
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>

          <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
            <div className="bg-card border border-borderSubtle rounded-2xl p-5 shadow-soft">
              <div className="flex items-center justify-between mb-4">
                <h2 className="text-sm font-semibold text-ink flex items-center gap-2">
                  <Server className="h-4 w-4 text-ocean" />
                  Server Nodes
                </h2>
                <SimulatedDataBadge label="Simulated" />
              </div>
              <div className="space-y-2.5">
                {details.servers.map((s) => (
                  <div
                    key={s.id}
                    className="p-3 rounded-xl bg-canvas border border-borderSubtle flex items-center justify-between text-xs"
                  >
                    <div>
                      <div className="font-semibold text-ink">{s.hostname}</div>
                      <div className="text-mutedInk">
                        {s.rack_id} · {s.hardware_tier}
                      </div>
                    </div>
                    <div className="text-right">
                      <div className="text-ink">
                        CPU {s.cpu_utilization_pct}% · GPU {s.gpu_utilization_pct}%
                      </div>
                      <div className="text-successGreen font-medium">{s.status}</div>
                    </div>
                  </div>
                ))}
              </div>
            </div>

            <div className="bg-card border border-borderSubtle rounded-2xl p-5 shadow-soft">
              <div className="flex items-center justify-between mb-4">
                <h2 className="text-sm font-semibold text-ink flex items-center gap-2">
                  <Activity className="h-4 w-4 text-ocean" />
                  Active Workloads
                </h2>
                <SimulatedDataBadge label="Simulated" />
              </div>
              <div className="space-y-2.5">
                {details.workloads.map((w) => (
                  <div
                    key={w.id}
                    className="p-3 rounded-xl bg-canvas border border-borderSubtle flex items-center justify-between text-xs"
                  >
                    <div>
                      <div className="font-semibold text-ink">{w.workload_name}</div>
                      <div className="text-mutedInk">
                        {w.hostname} · {w.workload_type}
                      </div>
                    </div>
                    <div className="text-right">
                      <div className="text-ink font-medium">{w.power_draw_kw} kW</div>
                      <div className={w.is_deferrable ? "text-ocean font-medium" : "text-mutedInk"}>
                        {w.is_deferrable ? "Deferrable" : `Priority: ${w.priority}`}
                      </div>
                    </div>
                  </div>
                ))}
              </div>
            </div>
          </div>
        </>
      )}
    </div>
  );
}
