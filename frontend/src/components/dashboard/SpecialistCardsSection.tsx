import {
  Building2,
  CloudCog,
  Cpu,
  Droplets,
  Flame,
  Zap,
} from "lucide-react";

interface SpecialistRecord {
  agent_id: string;
  domain: string;
  findings: string;
  relevant_baseline_measurements?: Record<string, unknown>;
  recommendations?: string[];
  evidence_references?: Array<{ doc_name?: string; page_number?: number }>;
  constraints?: string[];
  limitations?: string[];
}

const SPECIALIST_META: Record<
  string,
  {
    title: string;
    icon: typeof Cpu;
    accentBg: string;
    accentBorder: string;
    accentText: string;
    benefitHint: string;
  }
> = {
  compute: {
    title: "Compute Specialist",
    icon: Cpu,
    accentBg: "bg-skyOcean/15",
    accentBorder: "border-skyOcean/50",
    accentText: "text-deepOcean",
    benefitHint: "Improves server utilization while protecting critical SLAs.",
  },
  energy: {
    title: "Energy Specialist",
    icon: Zap,
    accentBg: "bg-softMint",
    accentBorder: "border-seafoam",
    accentText: "text-successGreen",
    benefitHint: "Lowers facility PUE and overhead cooling electricity demand.",
  },
  water: {
    title: "Water Specialist",
    icon: Droplets,
    accentBg: "bg-skyOcean/20",
    accentBorder: "border-ocean/35",
    accentText: "text-ocean",
    benefitHint: "Reduces evaporative water loss and lowers site WUE.",
  },
  thermal: {
    title: "Thermal Specialist",
    icon: Flame,
    accentBg: "bg-warmSand",
    accentBorder: "border-amber-300/60",
    accentText: "text-deepOcean",
    benefitHint: "Safeguards thermal limits and expands recoverable waste heat.",
  },
  carbon: {
    title: "Carbon Specialist",
    icon: CloudCog,
    accentBg: "bg-softMint/70",
    accentBorder: "border-seafoam",
    accentText: "text-deepOcean",
    benefitHint: "Cuts Scope 2 emissions and lowers Carbon Usage Effectiveness.",
  },
  community: {
    title: "Community Specialist",
    icon: Building2,
    accentBg: "bg-warmSand/70",
    accentBorder: "border-amber-200",
    accentText: "text-deepOcean",
    benefitHint: "Evaluates realistic district heat reuse and local stewardship.",
  },
};

function cleanProse(text: string): string {
  return text.replace(/\*\*/g, "").replace(/\[Source:[^\]]+\]/g, "").trim();
}

function formatKeyMetrics(domain: string, metrics?: Record<string, unknown>): string[] {
  if (!metrics) return [];
  if (domain === "energy") {
    return [
      metrics.pue ? `PUE ${metrics.pue}` : "",
      metrics.electricity_energy_kwh ? `${Number(metrics.electricity_energy_kwh).toLocaleString()} kWh / 24h` : "",
      metrics.renewable_energy_share_pct !== undefined ? `${metrics.renewable_energy_share_pct}% renewable` : "",
    ].filter(Boolean);
  }
  if (domain === "water") {
    return [
      metrics.wue_l_per_kwh ? `WUE ${metrics.wue_l_per_kwh} L/kWh` : "",
      metrics.water_volume_litres ? `${Number(metrics.water_volume_litres).toLocaleString()} L / 24h` : "",
    ].filter(Boolean);
  }
  if (domain === "carbon") {
    return [
      metrics.cue_kg_co2e_per_kwh ? `CUE ${metrics.cue_kg_co2e_per_kwh} kg CO₂e/kWh` : "",
      metrics.carbon_emissions_kg_co2e ? `${Number(metrics.carbon_emissions_kg_co2e).toLocaleString()} kg CO₂e` : "",
    ].filter(Boolean);
  }
  if (domain === "thermal") {
    return [
      metrics.baseline_heat_generated_kwh_th
        ? `${Number(metrics.baseline_heat_generated_kwh_th).toLocaleString()} kWh_th generated`
        : "",
      metrics.heat_recovery_rate_pct !== undefined ? `${metrics.heat_recovery_rate_pct}% recovered` : "",
    ].filter(Boolean);
  }
  if (domain === "compute") {
    const util = (metrics.server_utilisation || {}) as Record<string, unknown>;
    return [
      metrics.server_count ? `${metrics.active_server_count}/${metrics.server_count} active servers` : "",
      util.avg_cpu_pct !== undefined ? `CPU ${util.avg_cpu_pct}%` : "",
      metrics.deferrable_load_kw ? `${metrics.deferrable_load_kw} kW deferrable` : "",
    ].filter(Boolean);
  }
  return [
    metrics.waste_heat_exported_kwh_th !== undefined
      ? `${Number(metrics.waste_heat_exported_kwh_th).toLocaleString()} kWh_th exported`
      : "",
  ].filter(Boolean);
}

export function SpecialistCardsSection({
  agentRecords,
}: {
  agentRecords: Record<string, unknown>;
}) {
  const entries = Object.entries(agentRecords) as Array<[string, SpecialistRecord]>;
  if (entries.length === 0) return null;

  return (
    <section className="space-y-4">
      <div>
        <h2 className="text-base font-semibold text-ink">
          Specialist Agent Assessments
        </h2>
        <p className="text-xs text-mutedInk mt-0.5">
          Domain-specific findings grounded in the shared operational baseline and sustainability guides.
        </p>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
        {entries.map(([domain, rec]) => {
          const meta = SPECIALIST_META[domain] || SPECIALIST_META.energy;
          const Icon = meta.icon;
          const metricPills = formatKeyMetrics(domain, rec.relevant_baseline_measurements);
          const recs = rec.recommendations || [];
          const refs = rec.evidence_references || [];

          return (
            <div
              key={domain}
              className="bg-card border border-borderSubtle rounded-2xl p-5 shadow-soft flex flex-col justify-between space-y-4"
            >
              <div className="space-y-3">
                <div className="flex items-center gap-3">
                  <div
                    className={`h-9 w-9 rounded-xl border flex items-center justify-center shrink-0 ${meta.accentBg} ${meta.accentBorder} ${meta.accentText}`}
                  >
                    <Icon className="h-4 w-4" />
                  </div>
                  <div>
                    <h3 className="text-sm font-semibold text-ink">{meta.title}</h3>
                    <span className="text-[11px] text-mutedInk">Domain Assessment</span>
                  </div>
                </div>

                {metricPills.length > 0 && (
                  <div className="flex flex-wrap gap-1.5">
                    {metricPills.map((pill, i) => (
                      <span
                        key={i}
                        className="px-2 py-0.5 rounded-full bg-canvas border border-borderSubtle text-[11px] font-medium text-deepOcean"
                      >
                        {pill}
                      </span>
                    ))}
                  </div>
                )}

                <p className="text-xs text-ink/90 leading-relaxed">
                  {cleanProse(rec.findings)}
                </p>

                {recs.length > 0 && (
                  <div className="space-y-1">
                    <div className="text-[11px] font-semibold text-deepOcean uppercase tracking-wide">
                      Recommended Action
                    </div>
                    <ul className="text-xs text-ink/85 space-y-1 list-disc list-inside">
                      {recs.slice(0, 2).map((r, i) => (
                        <li key={i}>{cleanProse(r)}</li>
                      ))}
                    </ul>
                  </div>
                )}
              </div>

              <div className="pt-3 border-t border-borderSubtle space-y-1.5 text-[11px]">
                <div className="text-successGreen font-medium">{meta.benefitHint}</div>
                {refs.length > 0 && (
                  <div className="text-mutedInk truncate">
                    Evidence:{" "}
                    {refs
                      .map((e) => `${e.doc_name} (p.${e.page_number})`)
                      .join(", ")}
                  </div>
                )}
              </div>
            </div>
          );
        })}
      </div>
    </section>
  );
}
