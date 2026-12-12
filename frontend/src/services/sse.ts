import { API_BASE_URL, extractErrorMessage } from "./api";
import type { PipelineCompletion, PipelineStep } from "../types/pipeline";

export interface SseCallbacks {
  onPipelineStarted?: (data: { run_id: string; total_steps: number }) => void;
  onStepStarted?: (step: PipelineStep) => void;
  onStepCompleted?: (step: PipelineStep) => void;
  onStepFailed?: (step: PipelineStep) => void;
  onPipelineCompleted?: (result: PipelineCompletion) => void;
  onError?: (message: string) => void;
}

export async function streamAnalysisPipeline(
  payload: { prompt: string; facility_id: number | null },
  token: string | null,
  callbacks: SseCallbacks,
  signal?: AbortSignal
): Promise<void> {
  const headers: Record<string, string> = {
    "Content-Type": "application/json",
    Accept: "text/event-stream",
  };
  if (token) {
    headers["Authorization"] = `Bearer ${token}`;
  }

  const response = await fetch(`${API_BASE_URL}/api/analysis/run`, {
    method: "POST",
    headers,
    body: JSON.stringify(payload),
    signal,
  });

  if (!response.ok || !response.body) {
    const errBody = await response.json().catch(() => ({}));
    throw new Error(extractErrorMessage(errBody, `SSE stream failed (${response.status})`));
  }

  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";

  const dispatchFrame = (rawFrame: string) => {
    let eventType = "message";
    const dataLines: string[] = [];

    for (const line of rawFrame.split("\n")) {
      const trimmed = line.replace(/\r$/, "");
      if (trimmed.startsWith("event:")) {
        eventType = trimmed.slice(6).trim();
      } else if (trimmed.startsWith("data:")) {
        dataLines.push(trimmed.slice(5).trim());
      }
    }

    if (dataLines.length === 0) return;
    const parsed = JSON.parse(dataLines.join("\n"));

    switch (eventType) {
      case "pipeline_started":
        callbacks.onPipelineStarted?.(parsed);
        break;
      case "step_started":
        callbacks.onStepStarted?.(parsed);
        break;
      case "step_completed":
        callbacks.onStepCompleted?.(parsed);
        break;
      case "step_failed":
        callbacks.onStepFailed?.(parsed);
        break;
      case "pipeline_completed":
        callbacks.onPipelineCompleted?.(parsed);
        break;
      case "pipeline_error":
        callbacks.onError?.(
          typeof parsed.error === "string"
            ? parsed.error
            : extractErrorMessage(parsed, "Pipeline execution failed.")
        );
        break;
    }
  };

  while (true) {
    const { value, done } = await reader.read();
    if (done) break;

    buffer += decoder.decode(value, { stream: true });
    const frames = buffer.split("\n\n");
    buffer = frames.pop() || "";
    for (const frame of frames) {
      if (frame.trim()) {
        dispatchFrame(frame);
      }
    }
  }

  if (buffer.trim()) {
    dispatchFrame(buffer);
  }
}
