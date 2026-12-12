"""Real-time SSE event formatting and async queue emitter (zero fake timers)."""

import asyncio
import json
from datetime import datetime, timezone
from typing import Any


def format_sse_frame(event_type: str, payload: dict[str, Any]) -> str:
    """Format a standard Server-Sent Events frame."""
    return f"event: {event_type}\ndata: {json.dumps(payload)}\n\n"


class PipelineEventEmitter:
    """Async queue-backed SSE emitter shared by LangGraph nodes."""

    def __init__(self, run_id: str) -> None:
        self.run_id = run_id
        self.queue: asyncio.Queue[str | None] = asyncio.Queue()
        self.recorded_steps: dict[int, dict[str, Any]] = {}

    async def emit_pipeline_started(self, prompt: str, total_steps: int) -> None:
        await self.queue.put(
            format_sse_frame(
                "pipeline_started",
                {
                    "run_id": self.run_id,
                    "prompt": prompt,
                    "total_steps": total_steps,
                    "started_at": datetime.now(timezone.utc).isoformat(),
                },
            )
        )

    async def emit_step_started(
        self,
        step_number: int,
        step_id: str,
        name: str,
        description: str,
    ) -> float:
        started_at = datetime.now(timezone.utc).isoformat()
        payload = {
            "run_id": self.run_id,
            "step_number": step_number,
            "step_id": step_id,
            "name": name,
            "description": description,
            "status": "running",
            "started_at": started_at,
            "duration_ms": None,
            "technical_details": {},
            "output_summary": "",
            "citations": [],
        }
        self.recorded_steps[step_number] = payload
        await self.queue.put(format_sse_frame("step_started", payload))
        return asyncio.get_running_loop().time()

    async def emit_step_completed(
        self,
        step_number: int,
        step_id: str,
        name: str,
        description: str,
        start_monotonic: float,
        output_summary: str,
        technical_details: dict[str, Any] | None = None,
        citations: list[dict[str, Any]] | None = None,
    ) -> dict[str, Any]:
        duration_ms = round((asyncio.get_running_loop().time() - start_monotonic) * 1000.0, 3)
        existing = self.recorded_steps.get(step_number, {})
        payload = {
            "run_id": self.run_id,
            "step_number": step_number,
            "step_id": step_id,
            "name": name,
            "description": description,
            "status": "completed",
            "started_at": existing.get("started_at") or datetime.now(timezone.utc).isoformat(),
            "duration_ms": duration_ms,
            "technical_details": technical_details or {},
            "output_summary": output_summary,
            "citations": citations or [],
        }
        self.recorded_steps[step_number] = payload
        await self.queue.put(format_sse_frame("step_completed", payload))
        return payload

    async def emit_step_failed(
        self,
        step_number: int,
        step_id: str,
        name: str,
        description: str,
        start_monotonic: float,
        error: str,
    ) -> None:
        duration_ms = round((asyncio.get_running_loop().time() - start_monotonic) * 1000.0, 3)
        payload = {
            "run_id": self.run_id,
            "step_number": step_number,
            "step_id": step_id,
            "name": name,
            "description": description,
            "status": "failed",
            "duration_ms": duration_ms,
            "technical_details": {"error": error},
            "output_summary": f"Step failed: {error}",
            "citations": [],
        }
        self.recorded_steps[step_number] = payload
        await self.queue.put(format_sse_frame("step_failed", payload))

    async def emit_pipeline_completed(self, final_payload: dict[str, Any]) -> None:
        await self.queue.put(format_sse_frame("pipeline_completed", final_payload))
        await self.queue.put(None)

    async def emit_pipeline_error(self, error: str) -> None:
        await self.queue.put(
            format_sse_frame(
                "pipeline_error",
                {"run_id": self.run_id, "error": error},
            )
        )
        await self.queue.put(None)
