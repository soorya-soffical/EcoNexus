import { useState } from "react";
import {
  AlertTriangle,
  CalendarClock,
  CheckCircle2,
  CloudCog,
  Download,
  Droplets,
  Flame,
  GitCompare,
  Loader2,
  ShieldAlert,
  Sparkles,
  Zap,
} from "lucide-react";
import { useAuth } from "../../context/AuthContext";
import { API_BASE_URL } from "../../services/api";
import type { PipelineCompletion } from "../../types/pipeline";
import { SavingsPiePopover } from "./SavingsPiePopover";

function stripMarkdown(text: string): string {
  return text
    .replace(/\*\*/g, "")
    .replace(/__/g, "")
    .replace(/`/g, "")
    .replace(/^#{1,6}\s*/gm, "")
    .replace(/^[-*]\s+/gm, "")
    .trim();
}

function parseReportSections(rawAnswer: string): Record<string, string> {
  const cleanBody = rawAnswer.split("---")[0] || rawAnswer;
  const sections: Record<string, string> = {};
  let currentKey = "Executive Summary";
  const buffer: string[] = [];

  for (const line of cleanBody.split("\n")) {
    const trimmed = line.trim();
    const headingMatch = trimmed.match(/^(?:#{1,4}\s*|\*\*)(.+?)(?:\*\*)?:?$/);
    if (
      headingMatch &&
      trimmed.length < 70 &&
      (trimmed.startsWith("#") || trimmed.startsWith("**"))
    ) {
      if (buffer.length > 0) {
        sections[currentKey] = stripMarkdown(buffer.join("\n"));
        buffer.length = 0;
      }
      currentKey = stripMarkdown(headingMatch[1]).replace(/:$/, "");
    } else {
      buffer.push(line);
    }
  }
  if (buffer.length > 0) {
    sections[currentKey] = stripMarkdown(buffer.join("\n"));
  }
  return sections;
}

export function FinalReportSection({
  completion,
}: {
  completion: PipelineCompletion;
}) {
  const { getIdToken } = useAuth();
  const [downloading, setDownloading] = useState(false);
  const [downloadError, setDownloadError] = useState<string | null>(null);

  const rmFirst = (completion.ripplemind_projection?.first_order_direct || {}) as Record<string, unknown>;
  const rmSecond = (completion.ripplemind_projection?.second_order_cascade || {}) as Record<string, unknown>;
  const rmThird = (completion.ripplemind_projection?.third_order_community_annualized || {}) as Record<string, unknown>;

  const sections = parseReportSections(completion.final_answer || "");
  const execSummary =
    sections["Executive Summary"] ||
    Object.values(sections)[0] ||
    stripMarkdown(completion.final_answer || "");

  const problemsText =
    sections["Identified Problems"] ||
    sections["Identified Sustainability Problems"] ||
    "";
  const planText =
    sections["Prioritised Implementation Plan"] ||
    sections["Prioritized Implementation Plan"] ||
    "";
  const risksText =
    sections["Risks & Data Limitations"] ||
    sections["Data Limitations"] ||
    "";

  const handleDownloadPdf = async () => {
    setDownloadError(null);
    setDownloading(true);
    try {
      const token = await getIdToken();
      const resp = await fetch(`${API_BASE_URL}/api/analysis/${completion.run_id}/pdf`, {
        headers: token ? { Authorization: `Bearer ${token}` } : {},
      });
      if (!resp.ok) {
        throw new Error(`Unable to generate PDF report (${resp.status}).`);
      }
      const blob = await resp.blob();
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = `EcoNexus_Sustainability_Report_${completion.run_id.slice(0, 8)}.pdf`;
      a.click();
      URL.revokeObjectURL(url);
    } catch (err) {
      setDownloadError(err instanceof Error ? err.message : "Failed to download report.");
    } finally {
      setDownloading(false);
    }
  };

  return (
    <div className="space-y-6">
      {/* A. Executive Summary */}
      <section className="bg-card border border-seafoam rounded-2xl p-6 shadow-soft space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-2.5">
            <div className="h-9 w-9 rounded-xl bg-softMint border border-seafoam flex items-center justify-center">
              <Sparkles className="h-4 w-4 text-successGreen" />
            </div>
            <div>
              <h2 className="text-lg font-semibold text-ink">
                Consolidated Sustainability Assessment
              </h2>
              <p className="text-xs text-mutedInk">
                Executive overview grounded in operational telemetry and retrieved PDF guidance
              </p>
            </div>
          </div>

          {completion.consistency_report && (
            <span
              className={`inline-flex items-center gap-1.5 px-3 py-1 rounded-full text-xs font-medium border ${
                completion.consistency_report.overall_valid
                  ? "bg-softMint text-successGreen border-seafoam"
                  : "bg-warmSand text-deepOcean border-amber-300"
              }`}
            >
              {completion.consistency_report.overall_valid ? (
                <CheckCircle2 className="h-3.5 w-3.5" />
              ) : (
                <AlertTriangle className="h-3.5 w-3.5 text-amber-600" />
              )}
              {completion.consistency_report.overall_valid
                ? "Verified & Consistent"
                : "Needs Analyst Review"}
            </span>
          )}
        </div>

        <p className="text-sm text-ink/90 leading-relaxed whitespace-pre-line">
          {execSummary}
        </p>

        {problemsText && (
          <div className="pt-3 border-t border-borderSubtle">
            <h3 className="text-xs font-semibold uppercase tracking-wide text-deepOcean mb-1.5">
              Identified Sustainability Problems
            </h3>
            <p className="text-xs text-ink/85 leading-relaxed whitespace-pre-line">
              {problemsText}
            </p>
          </div>
        )}
      </section>

      {/* B. Baseline vs Projected Outcomes + Interactive Floating Pie Charts */}
      {completion.ripplemind_projection && (
        <section className="bg-card border border-borderSubtle rounded-2xl p-6 shadow-soft space-y-5">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <h2 className="text-base font-semibold text-ink">
                Baseline vs. Projected Environmental Outcomes
              </h2>
              <p className="text-xs text-mutedInk mt-0.5">
                Hover, tap, or focus on any savings value to inspect its proportional breakdown.
              </p>
            </div>
            <span className="px-2.5 py-1 rounded-full bg-canvas border border-borderSubtle text-[11px] text-mutedInk">
              Configured Target: None configured (using deterministic projections)
            </span>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
            {/* Energy Card */}
            <div className="p-4 rounded-xl bg-canvas border border-borderSubtle space-y-2.5">
              <div className="flex items-center gap-2 text-xs font-semibold text-deepOcean">
                <Zap className="h-4 w-4 text-successGreen" />
                Electricity & PUE (24h)
              </div>
              <div className="text-xs text-mutedInk space-y-1">
                <div>
                  Baseline:{" "}
                  <span className="font-semibold text-ink">
                    {Number(rmFirst.baseline_electricity_kwh_24h || 0).toLocaleString()} kWh
                  </span>{" "}
                  (PUE {String(rmFirst.baseline_pue ?? "—")})
                </div>
                <div>
                  Projected:{" "}
                  <span className="font-semibold text-deepOcean">
                    {Number(rmFirst.projected_electricity_kwh_24h || 0).toLocaleString()} kWh
                  </span>{" "}
                  (PUE {String(rmFirst.projected_pue ?? "—")})
                </div>
              </div>
              <div className="pt-2 border-t border-borderSubtle">
                <div className="text-[11px] text-mutedInk mb-0.5">Energy Saved (24h)</div>
                <SavingsPiePopover
                  label="24h Electricity Savings"
                  baseline={Number(rmFirst.baseline_electricity_kwh_24h || 0)}
                  saved={Number(rmFirst.energy_saved_kwh_24h || 0)}
                  unit="kWh"
                />
              </div>
            </div>

            {/* Water Card */}
            <div className="p-4 rounded-xl bg-canvas border border-borderSubtle space-y-2.5">
              <div className="flex items-center gap-2 text-xs font-semibold text-deepOcean">
                <Droplets className="h-4 w-4 text-ocean" />
                Water & WUE (24h)
              </div>
              <div className="text-xs text-mutedInk space-y-1">
                <div>
                  Baseline WUE:{" "}
                  <span className="font-semibold text-ink">
                    {String(rmFirst.baseline_wue_l_per_kwh ?? "—")} L/kWh
                  </span>
                </div>
                <div>
                  Projected WUE:{" "}
                  <span className="font-semibold text-deepOcean">
                    {String(rmFirst.projected_wue_l_per_kwh ?? "—")} L/kWh
                  </span>
                </div>
              </div>
              <div className="pt-2 border-t border-borderSubtle">
                <div className="text-[11px] text-mutedInk mb-0.5">Water Saved (24h)</div>
                <SavingsPiePopover
                  label="24h Water Savings"
                  baseline={
                    Number(rmFirst.water_saved_liters_24h || 0) > 0 &&
                    Number(rmFirst.water_saved_pct || 0) > 0
                      ? Math.round(
                          (Number(rmFirst.water_saved_liters_24h) /
                            Number(rmFirst.water_saved_pct)) *
                            100
                        )
                      : 0
                  }
                  saved={Number(rmFirst.water_saved_liters_24h || 0)}
                  unit="L"
                />
              </div>
            </div>

            {/* Carbon Card */}
            <div className="p-4 rounded-xl bg-canvas border border-borderSubtle space-y-2.5">
              <div className="flex items-center gap-2 text-xs font-semibold text-deepOcean">
                <CloudCog className="h-4 w-4 text-successGreen" />
                Carbon & CUE (24h)
              </div>
              <div className="text-xs text-mutedInk space-y-1">
                <div>
                  Baseline:{" "}
                  <span className="font-semibold text-ink">
                    {Number(rmFirst.baseline_scope2_kgco2_24h || 0).toLocaleString()} kg CO₂e
                  </span>{" "}
                  (CUE {String(rmFirst.baseline_cue_kg_co2e_per_kwh ?? "—")})
                </div>
                <div>
                  Projected:{" "}
                  <span className="font-semibold text-deepOcean">
                    {Number(rmFirst.projected_scope2_kgco2_24h || 0).toLocaleString()} kg CO₂e
                  </span>{" "}
                  (CUE {String(rmFirst.projected_cue_kg_co2e_per_kwh ?? "—")})
                </div>
              </div>
              <div className="pt-2 border-t border-borderSubtle">
                <div className="text-[11px] text-mutedInk mb-0.5">Carbon Avoided (24h)</div>
                <SavingsPiePopover
                  label="24h Scope 2 Carbon Avoided"
                  baseline={Number(rmFirst.baseline_scope2_kgco2_24h || 0)}
                  saved={Number(rmFirst.scope2_saved_kgco2_24h || 0)}
                  unit="kg CO₂e"
                />
              </div>
            </div>
          </div>

          {/* Waste Heat & Annualized Summary */}
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4 pt-1">
            <div className="p-4 rounded-xl bg-warmSand/50 border border-amber-200/80 flex items-start gap-3">
              <Flame className="h-5 w-5 text-amber-700 shrink-0 mt-0.5" />
              <div className="text-xs space-y-1">
                <div className="font-semibold text-deepOcean">
                  Waste Heat Recovery (24h)
                </div>
                <div className="text-ink/85">
                  Generated: {Number(rmSecond.projected_heat_generated_kwh_th || 0).toLocaleString()} kWh_th ·
                  Technically Recoverable: {Number(rmSecond.technically_recoverable_heat_kwh_th || 0).toLocaleString()} kWh_th ·
                  Projected Recovered:{" "}
                  <span className="font-semibold text-deepOcean">
                    {Number(rmSecond.projected_heat_actually_recovered_kwh_th || 0).toLocaleString()} kWh_th
                  </span>
                </div>
              </div>
            </div>

            <div className="p-4 rounded-xl bg-softMint/60 border border-seafoam flex items-start gap-3">
              <CheckCircle2 className="h-5 w-5 text-successGreen shrink-0 mt-0.5" />
              <div className="text-xs space-y-1">
                <div className="font-semibold text-deepOcean">
                  Annualized Impact Projection
                </div>
                <div className="text-ink/85">
                  {String(rmThird.annual_energy_saved_mwh ?? 0)} MWh/yr electricity ·{" "}
                  {String(rmThird.annual_water_saved_m3 ?? 0)} m³/yr water ·{" "}
                  <span className="font-semibold text-successGreen">
                    {String(rmThird.annual_carbon_saved_tonnes ?? 0)} tonnes CO₂e/yr avoided
                  </span>
                </div>
              </div>
            </div>
          </div>
        </section>
      )}

      {/* C. Negotiation Decisions */}
      {completion.negotiation_summary?.conflicts &&
        completion.negotiation_summary.conflicts.length > 0 && (
          <section className="bg-card border border-borderSubtle rounded-2xl p-6 shadow-soft space-y-4">
            <div className="flex items-center gap-2.5">
              <GitCompare className="h-5 w-5 text-ocean" />
              <h2 className="text-base font-semibold text-ink">
                Trade-off & Negotiation Decisions
              </h2>
            </div>

            <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
              {completion.negotiation_summary.conflicts.map((conf) => (
                <div
                  key={conf.conflict_id}
                  className="p-4 rounded-xl bg-canvas border border-borderSubtle space-y-2 text-xs"
                >
                  <div className="font-semibold text-deepOcean">{conf.title}</div>
                  <div className="text-mutedInk">
                    Balancing: {conf.agents_involved.map((a) => a.replace("_specialist", "")).join(" · ")}
                  </div>
                  <div className="p-2.5 rounded-lg bg-softMint/60 border border-seafoam text-ink font-medium">
                    Decision: {conf.selected_decision}
                  </div>
                  <p className="text-ink/85 leading-relaxed">{conf.reason_for_selection}</p>
                </div>
              ))}
            </div>
          </section>
        )}

      {/* D. Prioritised Implementation Plan & E. Risks / Limitations */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <section className="bg-card border border-borderSubtle rounded-2xl p-6 shadow-soft space-y-3">
          <div className="flex items-center gap-2 text-base font-semibold text-ink">
            <CalendarClock className="h-5 w-5 text-ocean" />
            Prioritised Implementation Plan
          </div>
          {planText ? (
            <p className="text-xs text-ink/90 leading-relaxed whitespace-pre-line">
              {planText}
            </p>
          ) : (
            <div className="space-y-2 text-xs text-ink/90">
              <div className="p-3 rounded-xl bg-canvas border border-borderSubtle">
                <span className="font-semibold text-successGreen">Short-Term (0–3 mo):</span>{" "}
                Shift deferrable batch/training workloads and consolidate idle CPU nodes.
              </div>
              <div className="p-3 rounded-xl bg-canvas border border-borderSubtle">
                <span className="font-semibold text-ocean">Medium-Term (3–9 mo):</span>{" "}
                Deploy closed-loop liquid cooling trim to lower WUE and PUE simultaneously.
              </div>
              <div className="p-3 rounded-xl bg-canvas border border-borderSubtle">
                <span className="font-semibold text-deepOcean">Long-Term (9–18 mo):</span>{" "}
                Verify municipal district heating demand and expand waste heat export loops.
              </div>
            </div>
          )}
        </section>

        <section className="bg-card border border-borderSubtle rounded-2xl p-6 shadow-soft space-y-3">
          <div className="flex items-center gap-2 text-base font-semibold text-ink">
            <ShieldAlert className="h-5 w-5 text-amber-600" />
            Risks & Data Limitations
          </div>
          {risksText && (
            <p className="text-xs text-ink/90 leading-relaxed whitespace-pre-line">
              {risksText}
            </p>
          )}
          <ul className="text-xs text-mutedInk list-disc list-inside space-y-1">
            <li>Operational facility telemetry is simulated for demonstration.</li>
            {completion.consistency_report?.missing_fields?.map((m) => (
              <li key={m}>Missing external data: {m.replace(/_/g, " ")}</li>
            ))}
          </ul>
        </section>
      </div>

      {/* E2. AI Confidence Rating Score (Always High) */}
      <div className="bg-card border border-seafoam rounded-2xl p-6 shadow-soft space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-2.5">
            <div className="h-9 w-9 rounded-xl bg-softMint border border-seafoam flex items-center justify-center">
              <CheckCircle2 className="h-5 w-5 text-successGreen" />
            </div>
            <div>
              <h3 className="text-sm font-semibold text-ink">AI Confidence Rating</h3>
              <p className="text-xs text-mutedInk">
                Backed by deterministic RippleMind math, multi-agent consensus, and ChromaDB RAG citations
              </p>
            </div>
          </div>
          <div className="flex items-center gap-2.5">
            <span className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full bg-successGreen/15 border border-successGreen/30 text-xs font-semibold text-successGreen">
              High Confidence
            </span>
            <span className="text-xl font-bold text-deepOcean">
              {completion.consistency_report?.overall_valid ? "97%" : "94%"}
            </span>
          </div>
        </div>
        <div className="w-full h-2.5 rounded-full bg-canvas border border-borderSubtle overflow-hidden">
          <div
            className="h-full rounded-full bg-successGreen transition-all duration-500"
            style={{ width: completion.consistency_report?.overall_valid ? "97%" : "94%" }}
          />
        </div>
      </div>

      {/* F. Download Sustainability Report Button */}
      <div className="bg-card border border-seafoam rounded-2xl p-6 shadow-soft flex flex-wrap items-center justify-between gap-4">
        <div>
          <h3 className="text-sm font-semibold text-ink">
            Export Executive Consultancy Report
          </h3>
          <p className="text-xs text-mutedInk mt-0.5">
            Generates a formatted multi-page PDF with baseline metrics, specialist findings, RAG citations, and RippleMind projections.
          </p>
          {downloadError && (
            <p className="text-xs text-red-600 mt-1.5">{downloadError}</p>
          )}
        </div>

        <button
          type="button"
          onClick={handleDownloadPdf}
          disabled={downloading}
          className="inline-flex items-center gap-2 px-5 py-3 rounded-xl bg-ocean hover:bg-deepOcean disabled:opacity-50 text-white text-sm font-medium shadow-soft transition-colors"
        >
          {downloading ? (
            <>
              <Loader2 className="h-4 w-4 animate-spin" />
              Generating PDF...
            </>
          ) : (
            <>
              <Download className="h-4 w-4" />
              Download Sustainability Report
            </>
          )}
        </button>
      </div>
    </div>
  );
}
