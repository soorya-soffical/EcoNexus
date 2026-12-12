import asyncio
import json
import uuid
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import Response, StreamingResponse
from pydantic import BaseModel, Field

from app.agents.events import PipelineEventEmitter
from app.agents.graph import run_econexus_pipeline
from app.auth.firebase import get_current_user
from app.db.sqlite import get_sqlite_connection
from app.rag.report_pdf import generate_analysis_pdf_bytes

router = APIRouter(prefix="/api/analysis", tags=["analysis"])


class AnalysisRunRequest(BaseModel):
    prompt: str = Field(..., min_length=1, max_length=3000)
    facility_id: int | None = None


@router.post("/run")
async def run_analysis_sse(
    payload: AnalysisRunRequest,
    current_user: dict[str, Any] = Depends(get_current_user),
) -> StreamingResponse:
    """Execute the multi-agent LangGraph pipeline and stream real-time SSE events."""
    run_id = str(uuid.uuid4())
    emitter = PipelineEventEmitter(run_id=run_id)

    async def runner():
        try:
            await run_econexus_pipeline(
                prompt=payload.prompt,
                user_uid=current_user["uid"],
                emitter=emitter,
                facility_id=payload.facility_id,
            )
        except Exception as exc:
            await emitter.emit_pipeline_error(str(exc))

    async def event_stream():
        task = asyncio.create_task(runner())
        try:
            while True:
                frame = await emitter.queue.get()
                if frame is None:
                    break
                yield frame
        finally:
            if not task.done():
                task.cancel()

    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@router.get("/history")
def list_analysis_history(
    limit: int = Query(default=20, ge=1, le=100),
    _: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    """List past multi-agent analysis runs."""
    conn = get_sqlite_connection()
    try:
        rows = conn.execute(
            """
            SELECT id, prompt, intent, domains_json, status, created_at, completed_at
            FROM analysis_runs
            ORDER BY created_at DESC
            LIMIT ?
            """,
            (limit,),
        ).fetchall()
        runs = []
        for r in rows:
            item = dict(r)
            item["domains"] = json.loads(item.pop("domains_json") or "[]")
            runs.append(item)
        return {"runs": runs}
    finally:
        conn.close()


@router.get("/{run_id}")
def get_analysis_run(
    run_id: str,
    _: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    """Retrieve a saved multi-agent analysis run with steps, citations, and projections."""
    conn = get_sqlite_connection()
    try:
        row = conn.execute(
            "SELECT * FROM analysis_runs WHERE id = ?",
            (run_id,),
        ).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Analysis run not found")

        data = dict(row)
        steps = json.loads(data["steps_json"] or "[]")
        shared_mem = None
        consistency = None
        for st in steps:
            if st.get("step_id") == "shared_memory":
                shared_mem = st.get("technical_details")
            if st.get("step_id") == "final_synthesis":
                consistency = (st.get("technical_details") or {}).get("consistency_report")

        return {
            "run_id": data["id"],
            "prompt": data["prompt"],
            "intent": data["intent"],
            "selected_domains": json.loads(data["domains_json"] or "[]"),
            "status": data["status"],
            "final_answer": data["final_answer"],
            "shared_memory": shared_mem,
            "consistency_report": consistency,
            "negotiation_summary": json.loads(data["negotiation_summary_json"] or "null"),
            "ripplemind_projection": json.loads(data["ripplemind_projection_json"] or "null"),
            "citations": json.loads(data["citations_json"] or "[]"),
            "steps": steps,
            "created_at": data["created_at"],
            "completed_at": data["completed_at"],
        }
    finally:
        conn.close()


@router.get("/{run_id}/pdf")
def export_analysis_pdf(
    run_id: str,
    current_user: dict[str, Any] = Depends(get_current_user),
) -> Response:
    """Export a saved analysis run as a downloadable PDF report."""
    run_data = get_analysis_run(run_id=run_id, _=current_user)
    pdf_bytes = generate_analysis_pdf_bytes(run_data)
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="econexus_report_{run_id[:8]}.pdf"'
        },
    )
