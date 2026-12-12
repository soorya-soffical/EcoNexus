import { useState } from "react";
import { motion } from "framer-motion";
import {
  Activity,
  AlertTriangle,
  BookOpen,
  CheckCircle2,
  ChevronDown,
  ChevronUp,
  Compass,
  Cpu,
  Database,
  GitCompare,
  Layers,
  Loader2,
  Sparkles,
} from "lucide-react";
import type { PipelineStep } from "../../types/pipeline";

const STEP_ICONS: Record<string, typeof Compass> = {
  intent_extraction: Compass,
  domain_classification: Layers,
  rag_retrieval: BookOpen,
  specialist_analysis: Cpu,
  shared_memory: Database,
  negotiation: GitCompare,
  ripplemind_simulation: Activity,
  final_synthesis: Sparkles,
};

function cleanSummaryText(text?: string): string {
  if (!text) return "";
  return text
    .replace(/\*\*/g, "")
    .replace(/^#{1,6}\s+/gm, "")
    .trim();
}

function getStatusDisplay(step: PipelineStep, needsAttention?: boolean) {
  if (step.status === "running") {
    return {
      label: "Processing",
      badgeClass: "bg-skyOcean/20 text-deepOcean border-ocean/40",
      nodeClass: "bg-ocean text-white border-ocean ring-4 ring-skyOcean/35",
      cardClass: "bg-card border-ocean/60 shadow-pill",
      icon: <Loader2 className="h-3.5 w-3.5 animate-spin text-ocean" />,
    };
  }
  if (step.status === "failed") {
    return {
      label: "Failed",
      badgeClass: "bg-errorRed/10 text-errorRed border-errorRed/30",
      nodeClass: "bg-errorRed text-white border-errorRed",
      cardClass: "bg-card border-errorRed/50",
      icon: <AlertTriangle className="h-3.5 w-3.5 text-errorRed" />,
    };
  }
  if (step.status === "completed") {
    if (needsAttention) {
      return {
        label: "Needs attention",
        badgeClass: "bg-warningAmber/15 text-deepOcean border-warningAmber/40",
        nodeClass: "bg-warningAmber text-white border-warningAmber",
        cardClass: "bg-card border-warningAmber/50",
        icon: <AlertTriangle className="h-3.5 w-3.5 text-warningAmber" />,
      };
    }
    return {
      label: "Completed",
      badgeClass: "bg-softMint text-successGreen border-seafoam",
      nodeClass: "bg-successGreen text-white border-successGreen",
      cardClass: "bg-card border-seafoam",
      icon: <CheckCircle2 className="h-3.5 w-3.5 text-successGreen" />,
    };
  }
  return {
    label: "Waiting",
    badgeClass: "bg-canvas text-mutedInk border-borderSubtle",
    nodeClass: "bg-card text-mutedInk border-borderSubtle",
    cardClass: "bg-card border-borderSubtle",
    icon: <span className="h-2 w-2 rounded-full bg-mutedInk/50" />,
  };
}

export function LivePipelineTimeline({
  steps,
  consistencyValid,
}: {
  steps: PipelineStep[];
  consistencyValid?: boolean;
}) {
  const [expandedStep, setExpandedStep] = useState<number | null>(null);

  const completedCount = steps.filter((s) => s.status === "completed").length;
  const progressPct = Math.round((completedCount / Math.max(steps.length, 1)) * 100);

  return (
    <section className="bg-card border border-borderSubtle rounded-2xl p-5 sm:p-6 shadow-soft space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-base font-semibold text-ink">
            Sustainability Analysis Workflow
          </h2>
          <p className="text-xs text-mutedInk mt-0.5">
            Live progress across all eight intelligence stages.
          </p>
        </div>
        <div className="flex items-center gap-3">
          <span className="text-xs font-medium text-deepOcean">
            {completedCount} of {steps.length} stages completed
          </span>
          <div className="w-28 h-2 rounded-full bg-canvas border border-borderSubtle overflow-hidden">
            <motion.div
              className="h-full bg-successGreen rounded-full"
              initial={{ width: 0 }}
              animate={{ width: `${progressPct}%` }}
              transition={{ duration: 0.35 }}
            />
          </div>
        </div>
      </div>

      {/* Symmetrical Alternating Vertical Timeline */}
      <div className="relative">
        {/* Desktop central vertical spine */}
        <div
          aria-hidden="true"
          className="hidden md:block absolute left-1/2 top-5 bottom-5 w-0.5 -translate-x-1/2 bg-borderSubtle pointer-events-none"
        />
        {/* Mobile left vertical spine */}
        <div
          aria-hidden="true"
          className="md:hidden absolute left-[18px] top-5 bottom-5 w-0.5 bg-borderSubtle pointer-events-none"
        />

        <div className="space-y-5">
          {steps.map((step, index) => {
            const StepIcon = STEP_ICONS[step.step_id] || Sparkles;
            const isOdd = step.step_number % 2 === 1;
            const isAttention =
              step.step_id === "final_synthesis" &&
              step.status === "completed" &&
              consistencyValid === false;
            const status = getStatusDisplay(step, isAttention);
            const isExpanded = expandedStep === step.step_number;
            const summary = cleanSummaryText(step.output_summary);

            const cardElement = (
              <motion.div
                initial={{ opacity: 0.85, y: 4 }}
                animate={{ opacity: 1, y: 0 }}
                transition={{ duration: 0.2, delay: index * 0.02 }}
                className={`w-full rounded-2xl border p-4 shadow-soft transition-colors ${status.cardClass}`}
              >
                <div className="flex flex-wrap items-start justify-between gap-2.5">
                  <div className="flex items-start gap-3 min-w-0 flex-1">
                    <div
                      className={`h-9 w-9 rounded-xl flex items-center justify-center shrink-0 border ${
                        step.status === "running"
                          ? "bg-skyOcean/20 text-ocean border-ocean/40"
                          : step.status === "completed"
                          ? "bg-softMint text-successGreen border-seafoam"
                          : step.status === "failed"
                          ? "bg-errorRed/10 text-errorRed border-errorRed/30"
                          : "bg-canvas text-mutedInk border-borderSubtle"
                      }`}
                    >
                      <StepIcon className="h-4 w-4" />
                    </div>
                    <div className="min-w-0">
                      <div className="text-[11px] font-semibold text-ocean">
                        Stage {step.step_number}
                      </div>
                      <h3 className="text-sm font-semibold text-ink leading-snug">
                        {step.name}
                      </h3>
                      <p className="text-xs text-mutedInk mt-0.5 leading-relaxed">
                        {step.description}
                      </p>
                    </div>
                  </div>

                  <span
                    className={`inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-[11px] font-medium border shrink-0 ${status.badgeClass}`}
                  >
                    {status.icon}
                    {status.label}
                  </span>
                </div>

                {summary && (
                  <div className="mt-3 pt-2.5 border-t border-borderSubtle/80">
                    <button
                      type="button"
                      onClick={() =>
                        setExpandedStep(isExpanded ? null : step.step_number)
                      }
                      aria-expanded={isExpanded}
                      className="inline-flex items-center gap-1 text-xs font-medium text-ocean hover:text-deepOcean transition-colors"
                    >
                      {isExpanded ? (
                        <>
                          Hide summary <ChevronUp className="h-3.5 w-3.5" />
                        </>
                      ) : (
                        <>
                          View summary <ChevronDown className="h-3.5 w-3.5" />
                        </>
                      )}
                    </button>

                    {isExpanded && (
                      <div className="mt-2 p-3 rounded-xl bg-canvas border border-borderSubtle text-xs text-ink leading-relaxed whitespace-pre-wrap max-h-48 overflow-y-auto">
                        {summary}
                      </div>
                    )}
                  </div>
                )}
              </motion.div>
            );

            const nodeElement = (
              <div
                className={`relative z-10 h-9 w-9 rounded-full border-2 flex items-center justify-center text-xs font-bold shadow-soft transition-colors ${status.nodeClass}`}
              >
                {step.step_number}
              </div>
            );

            return (
              <div key={step.step_id}>
                {/* Desktop / Tablet: 3-column symmetrical CSS Grid */}
                <div className="hidden md:grid md:grid-cols-[1fr_56px_1fr] items-center">
                  {/* Left Column */}
                  <div className="flex items-center">
                    {isOdd ? (
                      <>
                        <div className="flex-1 min-w-0">{cardElement}</div>
                        <div className="w-5 h-0.5 bg-borderSubtle shrink-0" />
                      </>
                    ) : (
                      <div />
                    )}
                  </div>

                  {/* Center Spine Node */}
                  <div className="flex items-center justify-center">
                    {nodeElement}
                  </div>

                  {/* Right Column */}
                  <div className="flex items-center">
                    {!isOdd ? (
                      <>
                        <div className="w-5 h-0.5 bg-borderSubtle shrink-0" />
                        <div className="flex-1 min-w-0">{cardElement}</div>
                      </>
                    ) : (
                      <div />
                    )}
                  </div>
                </div>

                {/* Mobile: Single-column vertical timeline with spine on the left */}
                <div className="grid grid-cols-[36px_1fr] items-center md:hidden">
                  <div className="flex items-center justify-center">
                    {nodeElement}
                  </div>
                  <div className="flex items-center min-w-0">
                    <div className="w-3 h-0.5 bg-borderSubtle shrink-0" />
                    <div className="flex-1 min-w-0">{cardElement}</div>
                  </div>
                </div>
              </div>
            );
          })}
        </div>
      </div>
    </section>
  );
}
