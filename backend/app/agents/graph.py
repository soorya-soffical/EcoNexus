"""Incremental LangGraph pipeline for EcoNexus AI (Milestone 5: 6 Specialists + Shared Memory + Negotiation)."""

import json
from datetime import datetime, timezone
from typing import Any

from langgraph.graph import END, START, StateGraph

from app.agents.events import PipelineEventEmitter
from app.agents.master import (
    ALL_DOMAINS,
    classify_domains_with_llm,
    extract_intent_with_llm,
    synthesize_final_recommendation,
)
from app.agents.negotiation import run_negotiation_engine
from app.agents.shared_memory import SharedAgentMemory
from app.agents.specialists import (
    load_simulated_operational_snapshot,
    run_specialist_agent,
)
from app.agents.state import AgentState
from app.calculations.ripplemind import simulate_ripplemind_impact
from app.db.sqlite import get_sqlite_connection
from app.rag.retriever import retrieve_domain_evidence


async def run_econexus_pipeline(
    prompt: str,
    user_uid: str,
    emitter: PipelineEventEmitter,
    facility_id: int | None = None,
) -> dict[str, Any]:
    """Execute the 7-step LangGraph pipeline and emit real-time SSE events."""
    run_id = emitter.run_id
    created_at = datetime.now(timezone.utc).isoformat()

    await emitter.emit_pipeline_started(prompt=prompt, total_steps=8)
    memory_store_ref: dict[str, SharedAgentMemory] = {}

    async def node_extract_intent(state: AgentState) -> dict[str, Any]:
        t0 = await emitter.emit_step_started(
            1,
            "intent_extraction",
            "Intent Extraction",
            "Master Agent extracts the core sustainability objective from your prompt.",
        )
        try:
            intent = await extract_intent_with_llm(state["prompt"])
            step = await emitter.emit_step_completed(
                1,
                "intent_extraction",
                "Intent Extraction",
                "Master Agent extracts the core sustainability objective from your prompt.",
                t0,
                output_summary=intent,
                technical_details={"model": "llama3.2:3b", "prompt_chars": len(state["prompt"])},
            )
            return {"intent": intent, "steps": [step]}
        except Exception as exc:
            await emitter.emit_step_failed(
                1, "intent_extraction", "Intent Extraction", "Failed", t0, str(exc)
            )
            raise

    async def node_classify_domains(state: AgentState) -> dict[str, Any]:
        t0 = await emitter.emit_step_started(
            2,
            "domain_classification",
            "Domain Classification",
            "Routing across Compute, Energy, Water, Carbon, Thermal, and Community specialists.",
        )
        try:
            domains = await classify_domains_with_llm(
                state["prompt"], available_domains=ALL_DOMAINS
            )
            step = await emitter.emit_step_completed(
                2,
                "domain_classification",
                "Domain Classification",
                "Routing across Compute, Energy, Water, Carbon, Thermal, and Community specialists.",
                t0,
                output_summary=f"Activated specialist domains: {', '.join(domains)}",
                technical_details={
                    "selected_domains": domains,
                    "available_domains": ALL_DOMAINS,
                    "router_model": "llama3.2:3b",
                },
            )
            return {"selected_domains": domains, "steps": state.get("steps", []) + [step]}
        except Exception as exc:
            await emitter.emit_step_failed(
                2, "domain_classification", "Domain Classification", "Failed", t0, str(exc)
            )
            raise

    async def node_rag_retrieval(state: AgentState) -> dict[str, Any]:
        t0 = await emitter.emit_step_started(
            3,
            "rag_retrieval",
            "RAG Evidence Retrieval",
            "Embedding query and retrieving page-cited sustainability passages from ChromaDB.",
        )
        try:
            selected = state.get("selected_domains") or ["energy"]
            matches, domain_evidence = await retrieve_domain_evidence(
                prompt=state["prompt"],
                selected_domains=selected,
                top_k_per_domain=3,
            )
            citations = [
                {
                    "chunk_id": m["chunk_id"],
                    "doc_name": m["doc_name"],
                    "page_number": m["page_number"],
                    "score": m["score"],
                    "text": m["text"],
                    "requested_by_domains": m.get("requested_by_domains", []),
                    "source_type": "RAG_KNOWLEDGE_BASE",
                }
                for m in matches
            ]
            step = await emitter.emit_step_completed(
                3,
                "rag_retrieval",
                "RAG Evidence Retrieval",
                "Embedding query and retrieving page-cited sustainability passages from ChromaDB.",
                t0,
                output_summary=(
                    f"Retrieved {len(matches)} unique passages across {len(selected)} domains from ChromaDB."
                    if matches
                    else "Knowledge base is currently empty (0 passages retrieved)."
                ),
                technical_details={
                    "embedding_model": "nomic-embed-text",
                    "embedding_dimension": 768,
                    "collection": "sustainability_docs",
                    "domains_queried": selected,
                    "matches_found": len(matches),
                },
                citations=citations,
            )
            return {
                "retrieved_chunks": matches,
                "domain_evidence": domain_evidence,
                "citations": citations,
                "steps": state.get("steps", []) + [step],
            }
        except Exception as exc:
            await emitter.emit_step_failed(
                3, "rag_retrieval", "RAG Evidence Retrieval", "Failed", t0, str(exc)
            )
            raise

    async def node_specialist_analysis(state: AgentState) -> dict[str, Any]:
        t0 = await emitter.emit_step_started(
            4,
            "specialist_analysis",
            "Specialist Agent Analysis",
            "Active domain specialists analyze SIMULATED SQLite telemetry + deterministic metrics + RAG evidence.",
        )
        try:
            snapshot = load_simulated_operational_snapshot(
                facility_id=state.get("facility_id"),
                analysis_id=run_id,
            )
            memory_store = SharedAgentMemory(analysis_id=run_id, baseline_snapshot=snapshot)
            memory_store_ref["store"] = memory_store
            selected = state.get("selected_domains") or ["energy"]
            specialist_outputs: dict[str, dict[str, Any]] = {}

            # Execute sequentially to keep 6 GB VRAM usage predictable
            # and publish/read structured findings via SharedAgentMemory
            domain_ev_map = state.get("domain_evidence") or {}
            for domain in selected:
                domain_chunks = domain_ev_map.get(domain) or state.get("retrieved_chunks", [])
                upstream = memory_store.read_for_agent(domain)
                out = await run_specialist_agent(
                    domain=domain,
                    prompt=state["prompt"],
                    snapshot=memory_store.get_baseline_copy(),
                    retrieved_chunks=domain_chunks,
                    intent=state.get("intent", ""),
                    upstream_findings=upstream,
                )
                specialist_outputs[domain] = out
                memory_store.publish(out)

            step = await emitter.emit_step_completed(
                4,
                "specialist_analysis",
                "Specialist Agent Analysis",
                "Active domain specialists analyze SIMULATED SQLite telemetry + deterministic metrics + RAG evidence.",
                t0,
                output_summary="\n\n".join(
                    f"• {out['title']}: {out['analysis']}"
                    for out in specialist_outputs.values()
                ),
                technical_details={
                    "data_label": "SIMULATED",
                    "specialists_executed": list(specialist_outputs.keys()),
                    "deterministic_snapshot": snapshot,
                },
                citations=state.get("citations", []),
            )
            return {
                "operational_snapshot": snapshot,
                "specialist_outputs": specialist_outputs,
                "steps": state.get("steps", []) + [step],
            }
        except Exception as exc:
            await emitter.emit_step_failed(
                4, "specialist_analysis", "Specialist Agent Analysis", "Failed", t0, str(exc)
            )
            raise

    async def node_shared_memory(state: AgentState) -> dict[str, Any]:
        t0 = await emitter.emit_step_started(
            5,
            "shared_memory",
            "Shared Agent Memory",
            "Consolidating specialist findings and SIMULATED baseline KPIs into shared memory.",
        )
        try:
            store = memory_store_ref.get("store")
            if store is not None:
                memory = store.finalize_for_negotiation()
            else:
                memory = state.get("shared_memory") or {}
            msg_count = len(memory.get("communication_log", []))
            rec_count = len(memory.get("agent_records", {}))
            step = await emitter.emit_step_completed(
                5,
                "shared_memory",
                "Shared Agent Memory",
                "Consolidating specialist findings and SIMULATED baseline KPIs into shared memory.",
                t0,
                output_summary=(
                    f"Published {rec_count} structured agent records and logged "
                    f"{msg_count} traceable inter-agent messages."
                ),
                technical_details=memory,
            )
            return {"shared_memory": memory, "steps": state.get("steps", []) + [step]}
        except Exception as exc:
            await emitter.emit_step_failed(
                5, "shared_memory", "Shared Agent Memory", "Failed", t0, str(exc)
            )
            raise

    async def node_negotiation(state: AgentState) -> dict[str, Any]:
        t0 = await emitter.emit_step_started(
            6,
            "negotiation",
            "Negotiation Engine",
            "Comparing competing recommendations and resolving cross-domain environmental trade-offs.",
        )
        try:
            negotiation = await run_negotiation_engine(
                prompt=state["prompt"],
                shared_memory=state.get("shared_memory", {}),
                specialist_outputs=state.get("specialist_outputs", {}),
                baseline=state.get("operational_snapshot"),
            )
            step = await emitter.emit_step_completed(
                6,
                "negotiation",
                "Negotiation Engine",
                "Comparing competing recommendations and resolving cross-domain environmental trade-offs.",
                t0,
                output_summary=negotiation.get("agreed_strategy", ""),
                technical_details=negotiation,
            )
            return {
                "negotiation_summary": negotiation,
                "steps": state.get("steps", []) + [step],
            }
        except Exception as exc:
            await emitter.emit_step_failed(
                6, "negotiation", "Negotiation Engine", "Failed", t0, str(exc)
            )
            raise

    async def node_ripplemind(state: AgentState) -> dict[str, Any]:
        t0 = await emitter.emit_step_started(
            7,
            "ripplemind_simulation",
            "RippleMind Impact Simulation",
            "Deterministic Python simulation of 1st, 2nd, and 3rd-order environmental consequences.",
        )
        try:
            projection = simulate_ripplemind_impact(
                snapshot=state.get("operational_snapshot", {}),
                selected_domains=state.get("selected_domains", []),
                negotiation_summary=state.get("negotiation_summary"),
            )
            if projection.get("status") == "INSUFFICIENT_DATA":
                summary = "RippleMind simulation paused: INSUFFICIENT_DATA for deterministic calculation."
            else:
                first = projection["first_order_direct"]
                third = projection["third_order_community_annualized"]
                summary = (
                    f"Projected SIMULATED impact ({projection['status']}): "
                    f"PUE {first['baseline_pue']} → {first['projected_pue']}, "
                    f"CUE {first['baseline_cue_kg_co2e_per_kwh']} → {first['projected_cue_kg_co2e_per_kwh']} kg CO2e/kWh, "
                    f"{first['energy_saved_kwh_24h']} kWh/day saved, "
                    f"{first['water_saved_liters_24h']} L/day water saved, "
                    f"{third['annual_carbon_saved_tonnes']} tonnes CO2e/year avoided."
                )
            step = await emitter.emit_step_completed(
                7,
                "ripplemind_simulation",
                "RippleMind Impact Simulation",
                "Deterministic Python simulation of 1st, 2nd, and 3rd-order environmental consequences.",
                t0,
                output_summary=summary,
                technical_details=projection,
            )
            return {
                "ripplemind_projection": projection,
                "steps": state.get("steps", []) + [step],
            }
        except Exception as exc:
            await emitter.emit_step_failed(
                7, "ripplemind_simulation", "RippleMind Impact Simulation", "Failed", t0, str(exc)
            )
            raise

    async def node_final_synthesis(state: AgentState) -> dict[str, Any]:
        t0 = await emitter.emit_step_started(
            8,
            "final_synthesis",
            "Master Agent Synthesis",
            "Synthesizing grounded, explainable recommendation with source citations.",
        )
        try:
            answer, consistency = await synthesize_final_recommendation(
                prompt=state["prompt"],
                intent=state.get("intent", ""),
                retrieved_chunks=state.get("retrieved_chunks", []),
                specialist_outputs=state.get("specialist_outputs", {}),
                negotiation_summary=state.get("negotiation_summary"),
                ripplemind_projection=state.get("ripplemind_projection"),
                baseline=state.get("operational_snapshot"),
                shared_memory=state.get("shared_memory"),
            )
            step = await emitter.emit_step_completed(
                8,
                "final_synthesis",
                "Master Agent Synthesis",
                "Synthesizing grounded, explainable recommendation with source citations.",
                t0,
                output_summary=answer,
                technical_details={
                    "model": "llama3.2:3b",
                    "data_label": "SIMULATED",
                    "consistency_report": consistency,
                },
                citations=state.get("citations", []),
            )
            return {
                "final_answer": answer,
                "consistency_report": consistency,
                "steps": state.get("steps", []) + [step],
            }
        except Exception as exc:
            await emitter.emit_step_failed(
                8, "final_synthesis", "Master Agent Synthesis", "Failed", t0, str(exc)
            )
            raise

    builder = StateGraph(AgentState)
    builder.add_node("extract_intent", node_extract_intent)
    builder.add_node("classify_domains", node_classify_domains)
    builder.add_node("rag_retrieval", node_rag_retrieval)
    builder.add_node("specialist_analysis", node_specialist_analysis)
    builder.add_node("shared_memory", node_shared_memory)
    builder.add_node("negotiation", node_negotiation)
    builder.add_node("ripplemind", node_ripplemind)
    builder.add_node("final_synthesis", node_final_synthesis)

    builder.add_edge(START, "extract_intent")
    builder.add_edge("extract_intent", "classify_domains")
    builder.add_edge("classify_domains", "rag_retrieval")
    builder.add_edge("rag_retrieval", "specialist_analysis")
    builder.add_edge("specialist_analysis", "shared_memory")
    builder.add_edge("shared_memory", "negotiation")
    builder.add_edge("negotiation", "ripplemind")
    builder.add_edge("ripplemind", "final_synthesis")
    builder.add_edge("final_synthesis", END)

    graph = builder.compile()
    final_state = await graph.ainvoke(
        {
            "run_id": run_id,
            "user_uid": user_uid,
            "prompt": prompt,
            "facility_id": facility_id,
            "steps": [],
        }
    )

    completed_at = datetime.now(timezone.utc).isoformat()
    conn = get_sqlite_connection()
    try:
        conn.execute(
            """
            INSERT INTO analysis_runs
            (id, user_uid, prompt, intent, domains_json, status, final_answer,
             negotiation_summary_json, ripplemind_projection_json, citations_json,
             steps_json, created_at, completed_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                run_id,
                user_uid,
                prompt,
                final_state.get("intent"),
                json.dumps(final_state.get("selected_domains", [])),
                "completed",
                final_state.get("final_answer"),
                json.dumps(final_state.get("negotiation_summary")),
                json.dumps(final_state.get("ripplemind_projection")),
                json.dumps(final_state.get("citations", [])),
                json.dumps(final_state.get("steps", [])),
                created_at,
                completed_at,
            ),
        )
        conn.commit()
    finally:
        conn.close()

    completion_payload = {
        "run_id": run_id,
        "status": "completed",
        "intent": final_state.get("intent"),
        "selected_domains": final_state.get("selected_domains", []),
        "final_answer": final_state.get("final_answer", ""),
        "citations": final_state.get("citations", []),
        "shared_memory": final_state.get("shared_memory"),
        "negotiation_summary": final_state.get("negotiation_summary"),
        "ripplemind_projection": final_state.get("ripplemind_projection"),
        "consistency_report": final_state.get("consistency_report"),
        "completed_at": completed_at,
    }
    await emitter.emit_pipeline_completed(completion_payload)
    return completion_payload
