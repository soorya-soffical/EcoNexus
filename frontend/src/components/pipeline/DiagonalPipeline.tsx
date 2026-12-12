import type { PipelineStep } from "../../types/pipeline";
import { PipelineStepCard } from "./PipelineStepCard";

function getNodeClass(status: PipelineStep["status"]) {
  switch (status) {
    case "running":
      return "bg-ocean text-white border-ocean ring-4 ring-skyOcean/35";
    case "completed":
      return "bg-successGreen text-white border-successGreen";
    case "failed":
      return "bg-errorRed text-white border-errorRed";
    default:
      return "bg-card text-mutedInk border-borderSubtle";
  }
}

export function DiagonalPipeline({ steps }: { steps: PipelineStep[] }) {
  return (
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
        {steps.map((step) => {
          const isOdd = step.step_number % 2 === 1;
          const nodeEl = (
            <div
              className={`relative z-10 h-9 w-9 rounded-full border-2 flex items-center justify-center text-xs font-bold shadow-soft ${getNodeClass(
                step.status
              )}`}
            >
              {step.step_number}
            </div>
          );

          return (
            <div key={step.step_id}>
              <div className="hidden md:grid md:grid-cols-[1fr_56px_1fr] items-center">
                <div className="flex items-center">
                  {isOdd ? (
                    <>
                      <div className="flex-1 min-w-0">
                        <PipelineStepCard step={step} />
                      </div>
                      <div className="w-5 h-0.5 bg-borderSubtle shrink-0" />
                    </>
                  ) : (
                    <div />
                  )}
                </div>

                <div className="flex items-center justify-center">{nodeEl}</div>

                <div className="flex items-center">
                  {!isOdd ? (
                    <>
                      <div className="w-5 h-0.5 bg-borderSubtle shrink-0" />
                      <div className="flex-1 min-w-0">
                        <PipelineStepCard step={step} />
                      </div>
                    </>
                  ) : (
                    <div />
                  )}
                </div>
              </div>

              <div className="grid grid-cols-[36px_1fr] items-center md:hidden">
                <div className="flex items-center justify-center">{nodeEl}</div>
                <div className="flex items-center min-w-0">
                  <div className="w-3 h-0.5 bg-borderSubtle shrink-0" />
                  <div className="flex-1 min-w-0">
                    <PipelineStepCard step={step} />
                  </div>
                </div>
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
}
