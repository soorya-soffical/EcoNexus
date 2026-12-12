"""Structured Shared Agent Memory and traceable inter-agent communication log."""

from copy import deepcopy
from datetime import datetime, timezone
from typing import Any

# Domain dependency routing so downstream specialists read relevant upstream findings
DOMAIN_READ_MAP: dict[str, list[str]] = {
    "compute": [],
    "energy": ["compute"],
    "water": ["energy", "thermal"],
    "thermal": ["energy", "water", "compute"],
    "carbon": ["compute", "energy", "thermal"],
    "community": ["thermal", "water", "carbon"],
}


class SharedAgentMemory:
    """In-run structured memory that prevents baseline mutation and logs agent messages."""

    def __init__(self, analysis_id: str, baseline_snapshot: dict[str, Any]) -> None:
        self.analysis_id = analysis_id
        self._immutable_baseline = deepcopy(baseline_snapshot)
        self.agent_records: dict[str, dict[str, Any]] = {}
        self.communication_log: list[dict[str, Any]] = []

    def get_baseline_copy(self) -> dict[str, Any]:
        """Return a deep copy so no agent can mutate the original baseline."""
        return deepcopy(self._immutable_baseline)

    def publish(self, specialist_output: dict[str, Any]) -> dict[str, Any]:
        """Publish a specialist agent's structured record into shared memory."""
        domain = specialist_output["domain"]
        agent_id = specialist_output.get("agent_id", f"{domain}_specialist")
        record = {
            "agent_id": agent_id,
            "domain": domain,
            "analysis_id": self.analysis_id,
            "findings": specialist_output.get("analysis", ""),
            "relevant_baseline_measurements": specialist_output.get("deterministic_metrics", {}),
            "recommendations": specialist_output.get("recommendations", []),
            "evidence_references": specialist_output.get("evidence", []),
            "confidence_or_evidence_quality": specialist_output.get(
                "evidence_quality", "telemetry_only_no_rag_citation"
            ),
            "constraints": specialist_output.get("constraints", []),
            "dependencies": specialist_output.get("dependencies", []),
            "potential_conflicts": specialist_output.get("potential_conflicts", []),
            "limitations": specialist_output.get("limitations", []),
            "published_at": datetime.now(timezone.utc).isoformat(),
        }
        self.agent_records[domain] = record
        return record

    def read_for_agent(self, receiving_domain: str) -> dict[str, Any]:
        """Retrieve relevant upstream findings for receiving_domain and log each message."""
        receiving_agent = f"{receiving_domain}_specialist"
        upstream_domains = DOMAIN_READ_MAP.get(receiving_domain, list(self.agent_records.keys()))
        received: dict[str, Any] = {}

        for src_domain in upstream_domains:
            rec = self.agent_records.get(src_domain)
            if not rec:
                continue
            received[src_domain] = {
                "agent_id": rec["agent_id"],
                "findings": rec["findings"],
                "recommendations": rec["recommendations"],
                "constraints": rec["constraints"],
                "potential_conflicts": rec["potential_conflicts"],
            }
            self.communication_log.append(
                {
                    "message_id": f"msg-{len(self.communication_log) + 1:03d}",
                    "analysis_id": self.analysis_id,
                    "from_agent": rec["agent_id"],
                    "to_agent": receiving_agent,
                    "shared_finding": rec["findings"],
                    "constraints_shared": rec["constraints"],
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                }
            )

        return received

    def finalize_for_negotiation(self) -> dict[str, Any]:
        """Log handoff to Negotiation Engine and return complete shared memory state."""
        for domain, rec in self.agent_records.items():
            self.communication_log.append(
                {
                    "message_id": f"msg-{len(self.communication_log) + 1:03d}",
                    "analysis_id": self.analysis_id,
                    "from_agent": rec["agent_id"],
                    "to_agent": "negotiation_engine",
                    "shared_finding": rec["findings"],
                    "constraints_shared": rec["constraints"],
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                }
            )

        return {
            "analysis_id": self.analysis_id,
            "data_source": self._immutable_baseline.get("data_source", "SQLite:SIMULATED"),
            "baseline_kpis": {
                "pue": self._immutable_baseline.get("pue"),
                "wue_l_per_kwh": self._immutable_baseline.get("wue_l_per_kwh"),
                "cue_kg_co2e_per_kwh": self._immutable_baseline.get("cue_kg_co2e_per_kwh"),
                "carbon_emissions_kg_co2e": self._immutable_baseline.get("carbon_emissions_kg_co2e"),
                "heat_recovery_rate_pct": self._immutable_baseline.get("heat_recovery_rate_pct"),
                "deferrable_load_kw": self._immutable_baseline.get("deferrable_load_kw"),
            },
            "agent_records": self.agent_records,
            "communication_log": self.communication_log,
        }
