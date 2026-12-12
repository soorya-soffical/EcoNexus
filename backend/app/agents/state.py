"""Shared LangGraph state schema for EcoNexus AI multi-agent orchestration."""

from typing import Any, TypedDict


class AgentState(TypedDict, total=False):
    run_id: str
    user_uid: str
    prompt: str
    facility_id: int | None

    # Step 1 & 2: Master Agent Intent & Domain Classification
    intent: str
    selected_domains: list[str]

    # Step 3: RAG Evidence Retrieval
    retrieved_chunks: list[dict[str, Any]]
    domain_evidence: dict[str, list[dict[str, Any]]]

    # Step 4: Simulated Operational Snapshot + Specialist Outputs
    operational_snapshot: dict[str, Any]
    specialist_outputs: dict[str, dict[str, Any]]

    # Step 5: Shared Agent Memory
    shared_memory: dict[str, Any]

    # Step 6: Negotiation Engine
    negotiation_summary: dict[str, Any]

    # Step 7: RippleMind Deterministic Simulator
    ripplemind_projection: dict[str, Any]

    # Step 8: Master Agent Final Synthesis & Validation
    final_answer: str
    consistency_report: dict[str, Any]
    citations: list[dict[str, Any]]

    # Persisted step records
    steps: list[dict[str, Any]]
