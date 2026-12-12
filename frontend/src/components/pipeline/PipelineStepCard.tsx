import { useState } from "react";
import {
  AlertCircle,
  CheckCircle2,
  ChevronDown,
  ChevronUp,
  Clock,
  Loader2,
} from "lucide-react";
import type { PipelineStep } from "../../types/pipeline";

function formatDuration(ms?: number | null): string {
  if (ms === null || ms === undefined) return "—";
  if (ms < 1) return `${ms.toFixed(2)} ms`;
  if (ms < 1000) return `${Math.round(ms)} ms`;
  return `${(ms / 1000).toFixed(2)} s`;
}

export function PipelineStepCard({ step }: { step: PipelineStep }) {
  const [expanded, setExpanded] = useState(false);

  const statusBadge = () => {
    switch (step.status) {
      case "running":
        return (
          <span className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-[11px] font-medium bg-skyOcean/20 text-deepOcean border border-ocean/40">
            <Loader2 className="h-3 w-3 animate-spin text-ocean" />
            Processing
          </span>
        );
      case "completed":
        return (
          <span className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-[11px] font-medium bg-softMint text-successGreen border border-seafoam">
            <CheckCircle2 className="h-3 w-3" />
            Completed
          </span>
        );
      case "failed":
        return (
          <span className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-[11px] font-medium bg-errorRed/10 text-errorRed border border-errorRed/30">
            <AlertCircle className="h-3 w-3" />
            Failed
          </span>
        );
      default:
        return (
          <span className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-[11px] font-medium bg-canvas text-mutedInk border border-borderSubtle">
            <Clock className="h-3 w-3" />
            Waiting
          </span>
        );
    }
  };

  return (
    <div
      className={`w-full bg-card border rounded-2xl p-5 shadow-soft transition-colors ${
        step.status === "running"
          ? "border-ocean/60 shadow-pill"
          : step.status === "completed"
          ? "border-seafoam"
          : step.status === "failed"
          ? "border-errorRed/50"
          : "border-borderSubtle"
      }`}
    >
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <span className="text-[11px] font-semibold text-ocean">
            Stage {step.step_number}
          </span>
          <h3 className="text-sm font-semibold text-ink">{step.name}</h3>
          <p className="text-xs text-mutedInk mt-0.5">{step.description}</p>
        </div>

        <div className="flex items-center gap-2 shrink-0">
          <span className="text-[11px] font-mono text-mutedInk">
            {formatDuration(step.duration_ms)}
          </span>
          {statusBadge()}
        </div>
      </div>

      {step.output_summary && (
        <div className="mt-3 p-3 rounded-xl bg-canvas border border-borderSubtle text-xs text-ink leading-relaxed whitespace-pre-wrap max-h-48 overflow-y-auto">
          {step.output_summary.replace(/\*\*/g, "").replace(/^#{1,6}\s+/gm, "")}
        </div>
      )}

      {step.citations && step.citations.length > 0 && (
        <div className="mt-3 flex flex-wrap gap-1.5">
          {step.citations.map((c) => (
            <span
              key={c.chunk_id}
              className="px-2 py-0.5 rounded-full bg-softMint border border-seafoam text-[11px] text-deepOcean"
            >
              {c.doc_name} · p.{c.page_number}
            </span>
          ))}
        </div>
      )}

      {step.technical_details && Object.keys(step.technical_details).length > 0 && (
        <div className="mt-3 pt-2.5 border-t border-borderSubtle">
          <button
            type="button"
            onClick={() => setExpanded((prev) => !prev)}
            className="inline-flex items-center gap-1 text-[11px] font-medium text-ocean hover:text-deepOcean transition-colors"
          >
            {expanded ? (
              <>
                Hide details <ChevronUp className="h-3.5 w-3.5" />
              </>
            ) : (
              <>
                View details <ChevronDown className="h-3.5 w-3.5" />
              </>
            )}
          </button>

          {expanded && (
            <pre className="mt-2 p-3 rounded-xl bg-canvas border border-borderSubtle text-[11px] text-ink font-mono overflow-x-auto">
              {JSON.stringify(step.technical_details, null, 2)}
            </pre>
          )}
        </div>
      )}
    </div>
  );
}
