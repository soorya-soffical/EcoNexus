import { useCallback, useEffect, useRef, useState, type ChangeEvent } from "react";
import { useNavigate } from "react-router-dom";
import {
  BookOpen,
  CloudCog,
  Cpu,
  Droplets,
  History,
  Zap,
} from "lucide-react";
import { FinalReportSection } from "../components/dashboard/FinalReportSection";
import { PromptPillBar } from "../components/dashboard/PromptPillBar";
import { RagEvidenceSection } from "../components/dashboard/RagEvidenceSection";
import { SpecialistCardsSection } from "../components/dashboard/SpecialistCardsSection";
import { SimulatedDataBadge } from "../components/layout/SimulatedDataBadge";
import { LivePipelineTimeline } from "../components/pipeline/LivePipelineTimeline";
import { useAuth } from "../context/AuthContext";
import { apiFetch } from "../services/api";
import { streamAnalysisPipeline } from "../services/sse";
import type { DashboardSummary } from "../types/datacenter";
import type {
  PipelineCompletion,
  PipelineStep,
  SavedAnalysisRun,
} from "../types/pipeline";

const INITIAL_STEPS: PipelineStep[] = [
  {
    step_number: 1,
    step_id: "intent_extraction",
    name: "Intent Extraction",
    description: "Understanding your sustainability goal and operational priorities.",
    status: "pending",
  },
  {
    step_number: 2,
    step_id: "domain_classification",
    name: "Domain Classification",
    description: "Selecting the relevant data center sustainability specialists.",
    status: "pending",
  },
  {
    step_number: 3,
    step_id: "rag_retrieval",
    name: "RAG Evidence Retrieval",
    description: "Searching your sustainability PDFs for relevant guidance.",
    status: "pending",
  },
  {
    step_number: 4,
    step_id: "specialist_analysis",
    name: "Specialist Agent Analysis",
    description: "Six domain specialists evaluate operational telemetry and evidence.",
    status: "pending",
  },
  {
    step_number: 5,
    step_id: "shared_memory",
    name: "Shared Agent Memory",
    description: "Sharing findings, constraints, and dependencies across agents.",
    status: "pending",
  },
  {
    step_number: 6,
    step_id: "negotiation",
    name: "Negotiation Engine",
    description: "Resolving trade-offs across energy, water, thermal, and carbon goals.",
    status: "pending",
  },
  {
    step_number: 7,
    step_id: "ripplemind_simulation",
    name: "RippleMind Impact Simulation",
    description: "Projecting direct, thermal cascade, and annualized environmental savings.",
    status: "pending",
  },
  {
    step_number: 8,
    step_id: "final_synthesis",
    name: "Master Agent Synthesis",
    description: "Validating consistency and preparing your sustainability report.",
    status: "pending",
  },
];

export function DashboardPage() {
  const { getIdToken } = useAuth();
  const navigate = useNavigate();

  const [selectedFacilityId, setSelectedFacilityId] = useState<string>("");
  const [summary, setSummary] = useState<DashboardSummary | null>(null);
  const [loadingSummary, setLoadingSummary] = useState(true);

  const [prompt, setPrompt] = useState("");
  const [uploadingPdf, setUploadingPdf] = useState(false);
  const [attachedDocName, setAttachedDocName] = useState<string | null>(null);

  const [showPipeline, setShowPipeline] = useState(false);
  const [running, setRunning] = useState(false);
  const [steps, setSteps] = useState<PipelineStep[]>(INITIAL_STEPS);
  const [completion, setCompletion] = useState<PipelineCompletion | null>(null);
  const [error, setError] = useState<string | null>(null);

  const abortRef = useRef<AbortController | null>(null);

  const loadSummary = useCallback(async () => {
    setLoadingSummary(true);
    try {
      const token = await getIdToken();
      const query = selectedFacilityId ? `?facility_id=${selectedFacilityId}` : "";
      const data = await apiFetch<DashboardSummary>(
        `/api/dashboard/summary${query}`,
        {},
        token
      );
      setSummary(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load dashboard.");
    } finally {
      setLoadingSummary(false);
    }
  }, [getIdToken, selectedFacilityId]);

  useEffect(() => {
    loadSummary();
  }, [loadSummary]);

  useEffect(() => {
    return () => {
      abortRef.current?.abort();
    };
  }, []);

  const handleAttachPdf = async (file: File) => {
    setError(null);
    setUploadingPdf(true);
    try {
      const token = await getIdToken();
      const formData = new FormData();
      formData.append("file", file);
      const res = await apiFetch<{ filename: string }>(
        "/api/rag/upload",
        { method: "POST", body: formData },
        token
      );
      setAttachedDocName(res.filename);
      await loadSummary();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to attach PDF.");
    } finally {
      setUploadingPdf(false);
    }
  };

  const handleRunAnalysis = async () => {
    if (!prompt.trim() || running) return;
    abortRef.current?.abort();
    const controller = new AbortController();
    abortRef.current = controller;

    setError(null);
    setCompletion(null);
    setShowPipeline(true);
    setSteps(INITIAL_STEPS.map((s) => ({ ...s, status: "pending" })));
    setRunning(true);

    try {
      const token = await getIdToken();
      await streamAnalysisPipeline(
        {
          prompt: prompt.trim(),
          facility_id: selectedFacilityId ? Number(selectedFacilityId) : null,
        },
        token,
        {
          onStepStarted: (step) => {
            setSteps((prev) =>
              prev.map((s) => (s.step_number === step.step_number ? step : s))
            );
          },
          onStepCompleted: (step) => {
            setSteps((prev) =>
              prev.map((s) => (s.step_number === step.step_number ? step : s))
            );
          },
          onStepFailed: (step) => {
            setSteps((prev) =>
              prev.map((s) => (s.step_number === step.step_number ? step : s))
            );
          },
          onPipelineCompleted: (result) => {
            setCompletion(result);
            loadSummary();
          },
          onError: (msg) => {
            setError(msg);
          },
        },
        controller.signal
      );
    } catch (err) {
      if ((err as Error).name !== "AbortError") {
        setError(err instanceof Error ? err.message : "Analysis failed.");
      }
    } finally {
      setRunning(false);
    }
  };

  const handleLoadRecentRun = async (runId: string) => {
    setError(null);
    try {
      const token = await getIdToken();
      const saved = await apiFetch<SavedAnalysisRun>(
        `/api/analysis/${runId}`,
        {},
        token
      );
      setPrompt(saved.prompt);
      setSteps(saved.steps.length ? saved.steps : INITIAL_STEPS);
      setCompletion(saved);
      setShowPipeline(true);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load saved analysis.");
    }
  };

  const agentRecords = completion?.shared_memory?.agent_records || {};

  return (
    <div className="space-y-8">
      {/* B. Dashboard Header */}
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div className="max-w-2xl space-y-2">
          <div className="flex items-center gap-2.5">
            <SimulatedDataBadge />
          </div>
          <h1 className="text-2xl sm:text-3xl font-bold text-ink tracking-tight">
            Environmental Intelligence for Smarter Data Centers
          </h1>
          <p className="text-sm sm:text-base text-mutedInk">
            Analyse operational inefficiencies, discover sustainability opportunities and simulate measurable environmental impact.
          </p>
        </div>

        <div className="w-full sm:w-auto">
          <label className="block text-[11px] font-medium text-mutedInk mb-1">
            Target Facility
          </label>
          <select
            value={selectedFacilityId}
            onChange={(e: ChangeEvent<HTMLSelectElement>) =>
              setSelectedFacilityId(e.target.value)
            }
            disabled={running}
            className="w-full sm:w-64 bg-card border border-borderSubtle rounded-xl px-3.5 py-2.5 text-sm text-ink shadow-soft focus:outline-none focus:border-ocean"
          >
            <option value="">All Simulated Facilities</option>
            {summary?.facilities.map((f) => (
              <option key={f.id} value={String(f.id)}>
                {f.code} — {f.name}
              </option>
            ))}
          </select>
        </div>
      </div>

      {/* C. Pill-shaped Live Analysis Prompt */}
      <PromptPillBar
        prompt={prompt}
        onPromptChange={setPrompt}
        onSubmit={handleRunAnalysis}
        onAttachPdf={handleAttachPdf}
        running={running}
        uploadingPdf={uploadingPdf}
        attachedDocName={attachedDocName}
      />

      {error && (
        <div className="p-4 rounded-2xl bg-red-50 border border-red-200 text-sm text-red-700">
          {error}
        </div>
      )}

      {/* D & E. Integrated Live 8-Stage Pipeline + Consolidated Assessment */}
      {showPipeline && (
        <div className="space-y-6">
          <LivePipelineTimeline
            steps={steps}
            consistencyValid={completion?.consistency_report?.overall_valid}
          />

          {completion && (
            <>
              <RagEvidenceSection citations={completion.citations || []} />
              <SpecialistCardsSection agentRecords={agentRecords} />
              <FinalReportSection completion={completion} />
            </>
          )}
        </div>
      )}

      {/* Operational KPI Snapshot Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <div className="bg-card border border-borderSubtle rounded-2xl p-5 shadow-soft">
          <div className="flex items-center justify-between text-xs text-mutedInk mb-2">
            <span className="flex items-center gap-1.5 font-medium">
              <Zap className="h-4 w-4 text-successGreen" />
              Energy (24h)
            </span>
            <span className="text-[11px] text-ocean font-medium">Simulated</span>
          </div>
          <div className="text-2xl font-bold text-ink">
            {loadingSummary || !summary
              ? "—"
              : `${summary.energy.total_kwh_24h.toLocaleString()} kWh`}
          </div>
          <div className="mt-2 text-xs text-mutedInk flex justify-between">
            <span>Avg PUE: {summary?.energy.avg_pue ?? "—"}</span>
            <span className="text-successGreen font-medium">
              {summary?.energy.avg_renewable_pct ?? "—"}% Renewable
            </span>
          </div>
        </div>

        <div className="bg-card border border-borderSubtle rounded-2xl p-5 shadow-soft">
          <div className="flex items-center justify-between text-xs text-mutedInk mb-2">
            <span className="flex items-center gap-1.5 font-medium">
              <Droplets className="h-4 w-4 text-ocean" />
              Water Usage (24h)
            </span>
            <span className="text-[11px] text-ocean font-medium">Simulated</span>
          </div>
          <div className="text-2xl font-bold text-ink">
            {loadingSummary || !summary
              ? "—"
              : `${summary.water.consumed_liters_24h.toLocaleString()} L`}
          </div>
          <div className="mt-2 text-xs text-mutedInk flex justify-between">
            <span>Avg WUE: {summary?.water.avg_wue ?? "—"} L/kWh</span>
          </div>
        </div>

        <div className="bg-card border border-borderSubtle rounded-2xl p-5 shadow-soft">
          <div className="flex items-center justify-between text-xs text-mutedInk mb-2">
            <span className="flex items-center gap-1.5 font-medium">
              <CloudCog className="h-4 w-4 text-successGreen" />
              Carbon Footprint (24h)
            </span>
            <span className="text-[11px] text-ocean font-medium">Simulated</span>
          </div>
          <div className="text-2xl font-bold text-ink">
            {loadingSummary || !summary
              ? "—"
              : `${summary.carbon.scope2_kg_24h.toLocaleString()} kg CO₂e`}
          </div>
          <div className="mt-2 text-xs text-mutedInk">
            Grid Intensity: {summary?.carbon.avg_grid_intensity_gco2_kwh ?? "—"} gCO₂/kWh
          </div>
        </div>

        <div className="bg-card border border-borderSubtle rounded-2xl p-5 shadow-soft">
          <div className="flex items-center justify-between text-xs text-mutedInk mb-2">
            <span className="flex items-center gap-1.5 font-medium">
              <Cpu className="h-4 w-4 text-deepOcean" />
              Server Utilization
            </span>
            <span className="text-[11px] text-ocean font-medium">Simulated</span>
          </div>
          <div className="text-2xl font-bold text-ink">
            {loadingSummary || !summary
              ? "—"
              : `${summary.utilization.avg_cpu_pct}% CPU`}
          </div>
          <div className="mt-2 text-xs text-mutedInk flex justify-between">
            <span>GPU Avg: {summary?.utilization.avg_gpu_pct ?? 0}%</span>
            <span>
              {summary?.utilization.active_servers ?? 0}/
              {summary?.utilization.total_servers ?? 0} Active
            </span>
          </div>
        </div>
      </div>

      {/* Knowledge Base & Recent Analyses */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
        <div className="bg-card border border-borderSubtle rounded-2xl p-5 shadow-soft space-y-3">
          <div className="flex items-center justify-between">
            <span className="text-sm font-semibold text-ink flex items-center gap-2">
              <BookOpen className="h-4 w-4 text-ocean" />
              Knowledge Base
            </span>
            <button
              type="button"
              onClick={() => navigate("/rag")}
              className="text-xs font-medium text-ocean hover:underline"
            >
              Open Explorer
            </button>
          </div>
          <div className="space-y-2 text-xs">
            <div className="flex justify-between text-mutedInk">
              <span>Indexed PDFs</span>
              <span className="font-semibold text-ink">
                {summary?.kb_stats.document_count ?? 0}
              </span>
            </div>
            <div className="flex justify-between text-mutedInk">
              <span>Total Pages</span>
              <span className="font-semibold text-ink">
                {summary?.kb_stats.total_pages ?? 0}
              </span>
            </div>
            <div className="flex justify-between text-mutedInk">
              <span>Indexed Passages</span>
              <span className="font-semibold text-ink">
                {summary?.kb_stats.total_chunks ?? 0}
              </span>
            </div>
          </div>
        </div>

        <div className="lg:col-span-2 bg-card border border-borderSubtle rounded-2xl p-5 shadow-soft space-y-3">
          <div className="flex items-center gap-2 text-sm font-semibold text-ink">
            <History className="h-4 w-4 text-ocean" />
            Recent Analyses
          </div>
          {summary && summary.recent_analyses.length > 0 ? (
            <div className="space-y-2">
              {summary.recent_analyses.map((run) => (
                <button
                  key={run.id}
                  type="button"
                  onClick={() => handleLoadRecentRun(run.id)}
                  className="w-full text-left p-3 rounded-xl bg-canvas border border-borderSubtle hover:border-ocean flex items-center justify-between gap-3 transition-colors"
                >
                  <span className="text-xs font-medium text-ink truncate">
                    {run.prompt}
                  </span>
                  <span className="px-2 py-0.5 rounded-full bg-softMint text-successGreen text-[11px] font-medium shrink-0">
                    {run.status}
                  </span>
                </button>
              ))}
            </div>
          ) : (
            <p className="text-xs text-mutedInk py-4 text-center">
              No analyses recorded yet. Describe a challenge above to begin.
            </p>
          )}
        </div>
      </div>
    </div>
  );
}
