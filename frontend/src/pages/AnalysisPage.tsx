import { useCallback, useEffect, useRef, useState, type FormEvent } from "react";
import { useLocation, useParams } from "react-router-dom";
import { Send } from "lucide-react";
import { FinalReportSection } from "../components/dashboard/FinalReportSection";
import { RagEvidenceSection } from "../components/dashboard/RagEvidenceSection";
import { SpecialistCardsSection } from "../components/dashboard/SpecialistCardsSection";
import { SimulatedDataBadge } from "../components/layout/SimulatedDataBadge";
import { LivePipelineTimeline } from "../components/pipeline/LivePipelineTimeline";
import { useAuth } from "../context/AuthContext";
import { apiFetch } from "../services/api";
import { streamAnalysisPipeline } from "../services/sse";
import type { Facility } from "../types/datacenter";
import type {
  PipelineCompletion,
  PipelineStep,
  SavedAnalysisRun,
} from "../types/pipeline";

const DEFAULT_STEPS: PipelineStep[] = [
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

export function AnalysisPage() {
  const { runId } = useParams<{ runId?: string }>();
  const location = useLocation();
  const { getIdToken } = useAuth();

  const initialPrompt =
    (location.state as { initialPrompt?: string } | null)?.initialPrompt || "";

  const [prompt, setPrompt] = useState(initialPrompt);
  const [facilities, setFacilities] = useState<Facility[]>([]);
  const [selectedFacilityId, setSelectedFacilityId] = useState<string>("");
  const [steps, setSteps] = useState<PipelineStep[]>(DEFAULT_STEPS);
  const [completion, setCompletion] = useState<PipelineCompletion | null>(null);
  const [running, setRunning] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const abortRef = useRef<AbortController | null>(null);
  const autoStartedRef = useRef(false);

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
        if (active) setFacilities(data.facilities);
      } catch {
        // Optional selector
      }
    }
    loadFacilities();
    return () => {
      active = false;
    };
  }, [getIdToken]);

  const startPipeline = useCallback(
    async (targetPrompt: string) => {
      if (!targetPrompt.trim() || running) return;
      abortRef.current?.abort();
      const controller = new AbortController();
      abortRef.current = controller;

      setError(null);
      setCompletion(null);
      setSteps(DEFAULT_STEPS.map((s) => ({ ...s, status: "pending" })));
      setRunning(true);

      try {
        const token = await getIdToken();
        await streamAnalysisPipeline(
          {
            prompt: targetPrompt.trim(),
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
            },
            onError: (msg) => {
              setError(msg);
            },
          },
          controller.signal
        );
      } catch (err) {
        if ((err as Error).name !== "AbortError") {
          setError(err instanceof Error ? err.message : "Pipeline failed");
        }
      } finally {
        setRunning(false);
      }
    },
    [getIdToken, running, selectedFacilityId]
  );

  useEffect(() => {
    if (!runId) return;
    let active = true;
    async function loadSaved() {
      try {
        const token = await getIdToken();
        const saved = await apiFetch<SavedAnalysisRun>(
          `/api/analysis/${runId}`,
          {},
          token
        );
        if (!active) return;
        setPrompt(saved.prompt);
        setSteps(saved.steps.length ? saved.steps : DEFAULT_STEPS);
        setCompletion(saved);
      } catch (err) {
        if (active) {
          setError(err instanceof Error ? err.message : "Failed to load saved run");
        }
      }
    }
    loadSaved();
    return () => {
      active = false;
    };
  }, [getIdToken, runId]);

  useEffect(() => {
    if (initialPrompt && !runId && !autoStartedRef.current) {
      autoStartedRef.current = true;
      startPipeline(initialPrompt);
    }
  }, [initialPrompt, runId, startPipeline]);

  useEffect(() => {
    return () => {
      abortRef.current?.abort();
    };
  }, []);

  const handleSubmit = (e: FormEvent) => {
    e.preventDefault();
    startPipeline(prompt);
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <div className="flex items-center gap-3">
            <h1 className="text-2xl font-bold text-ink">
              Sustainability Analysis Pipeline
            </h1>
            <SimulatedDataBadge />
          </div>
          <p className="text-sm text-mutedInk mt-1">
            Live multi-agent workflow streamed directly from the backend.
          </p>
        </div>

        <select
          value={selectedFacilityId}
          onChange={(e) => setSelectedFacilityId(e.target.value)}
          disabled={running}
          className="bg-card border border-borderSubtle rounded-xl px-3.5 py-2 text-sm text-ink shadow-soft focus:outline-none focus:border-ocean"
        >
          <option value="">All Simulated Facilities</option>
          {facilities.map((f) => (
            <option key={f.id} value={String(f.id)}>
              {f.code} — {f.name}
            </option>
          ))}
        </select>
      </div>

      <form
        onSubmit={handleSubmit}
        className="bg-card border border-borderSubtle rounded-2xl p-4 shadow-soft flex flex-col sm:flex-row gap-3"
      >
        <input
          type="text"
          value={prompt}
          onChange={(e) => setPrompt(e.target.value)}
          placeholder="Describe your data center sustainability challenge..."
          className="flex-1 bg-canvas border border-borderSubtle rounded-xl px-4 py-2.5 text-sm text-ink placeholder:text-mutedInk focus:outline-none focus:border-ocean"
        />
        <button
          type="submit"
          disabled={running || !prompt.trim()}
          className="inline-flex items-center justify-center gap-2 px-5 py-2.5 rounded-xl bg-ocean hover:bg-deepOcean disabled:opacity-50 text-white font-medium text-sm transition-colors shrink-0"
        >
          <Send className="h-4 w-4" />
          {running ? "Analysing..." : "Run Analysis"}
        </button>
      </form>

      {error && (
        <div className="p-4 rounded-2xl bg-errorRed/10 border border-errorRed/30 text-sm text-errorRed">
          {error}
        </div>
      )}

      <LivePipelineTimeline
        steps={steps}
        consistencyValid={completion?.consistency_report?.overall_valid}
      />

      {completion && (
        <>
          <RagEvidenceSection citations={completion.citations || []} />
          <SpecialistCardsSection
            agentRecords={completion.shared_memory?.agent_records || {}}
          />
          <FinalReportSection completion={completion} />
        </>
      )}
    </div>
  );
}
