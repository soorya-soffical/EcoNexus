"""Six structured specialist agents grounded in the immutable OperationalBaseline and ChromaDB RAG."""

import json
import re
from typing import Any

from app.db.operational_context import OperationalBaseline, build_operational_baseline
from app.rag.llm import generate_chat_completion
from app.rag.retriever import validate_citations

DOMAIN_CONFIGS: dict[str, dict[str, Any]] = {
    "compute": {
        "title": "Compute Specialist",
        "focus": "Individual server CPU/GPU utilization, workload consolidation, SLA/priority constraints, and deferrable jobs.",
    },
    "energy": {
        "title": "Energy Specialist",
        "focus": "Electrical power (kW) vs energy (kWh), PUE efficiency, overhead cooling/UPS losses, and demand shifting.",
    },
    "water": {
        "title": "Water Specialist",
        "focus": "Site water volume (L), flow rate (L/h), WUE (L/kWh), and thermal feasibility of low-water cooling alternatives.",
    },
    "thermal": {
        "title": "Thermal Specialist",
        "focus": "Intake/exhaust temperatures (C), cooling COP, and distinguishing generated vs recoverable vs actually recovered waste heat.",
    },
    "carbon": {
        "title": "Carbon Specialist",
        "focus": "Scope 2 operational emissions (kg CO2e), CUE (kg CO2e/kWh), documented grid carbon intensity, and renewable share.",
    },
    "community": {
        "title": "Community Specialist",
        "focus": "District heating/institutional heat reuse, delivered vs technically recoverable heat, and missing community demand data.",
    },
}


def load_simulated_operational_snapshot(
    facility_id: int | None = None,
    analysis_id: str = "ad-hoc",
) -> dict[str, Any]:
    """Build immutable OperationalBaseline once and return a JSON-serializable dict copy."""
    baseline: OperationalBaseline = build_operational_baseline(
        analysis_id=analysis_id,
        facility_id=facility_id,
    )
    return baseline.to_agent_dict()


def build_domain_facts(domain: str, snapshot: dict[str, Any]) -> dict[str, Any]:
    """Deterministically extract domain-specific operational facts from the central baseline."""
    period = snapshot.get("reporting_period", "24h")
    hours = float(snapshot.get("reporting_period_hours") or 24.0)

    if domain == "compute":
        servers = snapshot.get("servers", [])
        workloads = snapshot.get("workloads", [])
        consolidation_candidates = []
        blocked_servers = []
        for s in servers:
            cpu = float(s["cpu_utilization_pct"])
            gpu = s["gpu_utilization_pct"]
            mem = float(s["memory_utilization_pct"])
            is_idle = s["status"] == "idle"
            gpu_low = gpu is None or float(gpu) < 25.0
            if is_idle or (cpu < 35.0 and gpu_low and mem < 50.0):
                consolidation_candidates.append(
                    {
                        "server_id": s["id"],
                        "hostname": s["hostname"],
                        "rack_id": s["rack_id"],
                        "hardware_tier": s["hardware_tier"],
                        "cpu_utilization_pct": cpu,
                        "gpu_utilization_pct": gpu,
                        "memory_utilization_pct": mem,
                        "status": s["status"],
                        "identified_inefficiency": (
                            "Idle node" if is_idle else "Low CPU, GPU, and memory utilization"
                        ),
                    }
                )
            elif cpu < 40.0 and not gpu_low:
                blocked_servers.append(
                    {
                        "server_id": s["id"],
                        "hostname": s["hostname"],
                        "cpu_utilization_pct": cpu,
                        "gpu_utilization_pct": gpu,
                        "reason": "CPU is moderate/low but GPU utilization is active; cannot consolidate on CPU alone.",
                    }
                )

        deferrable_jobs = [
            {
                "workload_id": w["id"],
                "workload_name": w["workload_name"],
                "hostname": w["hostname"],
                "priority": w["priority"],
                "power_draw_kw": w["power_draw_kw"],
                "duration_hours": w["duration_hours"],
            }
            for w in workloads
            if w["is_deferrable"]
        ]
        return {
            "data_source": snapshot.get("data_source"),
            "reporting_period": period,
            "server_count": snapshot.get("server_count"),
            "active_server_count": snapshot.get("active_server_count"),
            "server_utilisation": snapshot.get("server_utilisation"),
            "underutilized_servers": consolidation_candidates,
            "consolidation_blocked_servers": blocked_servers,
            "deferrable_workloads": deferrable_jobs,
            "deferrable_load_kw": snapshot.get("deferrable_load_kw"),
            "sla_constraint": "High-priority inference and web workloads must not be deferred; GPU-active nodes cannot be consolidated based on CPU alone.",
        }

    if domain == "energy":
        it_kwh = float(snapshot.get("it_energy_kwh") or 0.0)
        tot_kwh = float(snapshot.get("electricity_energy_kwh") or 0.0)
        overhead_kwh = round(max(tot_kwh - it_kwh, 0.0), 2)
        return {
            "data_source": snapshot.get("data_source"),
            "reporting_period": period,
            "reporting_period_hours": hours,
            "electricity_power_kw": snapshot.get("electricity_power_kw"),
            "it_power_kw": snapshot.get("it_power_kw"),
            "electricity_energy_kwh": tot_kwh,
            "electricity_energy_kwh_year": snapshot.get("electricity_energy_kwh_year"),
            "electricity_energy_mwh_year": snapshot.get("electricity_energy_mwh_year"),
            "it_energy_kwh": it_kwh,
            "facility_overhead_energy_kwh": overhead_kwh,
            "pue": snapshot.get("pue"),
            "pue_units": "dimensionless",
            "renewable_energy_share_pct": snapshot.get("renewable_energy_share"),
            "deferrable_load_kw": snapshot.get("deferrable_load_kw"),
            "standard_units": {"power": "kW", "energy_daily": "kWh/day", "energy_annual": "kWh/year & MWh/year", "pue": "dimensionless"},
        }

    if domain == "water":
        return {
            "data_source": snapshot.get("data_source"),
            "reporting_period": period,
            "water_volume_litres": snapshot.get("water_volume_litres"),
            "water_volume_m3_year": snapshot.get("water_volume_m3_year"),
            "water_withdrawal_litres": snapshot.get("water_withdrawal_litres"),
            "water_flow_litres_per_hour": snapshot.get("water_flow_litres_per_hour"),
            "wue_l_per_kwh": snapshot.get("wue_l_per_kwh"),
            "cooling_temperature_celsius": snapshot.get("cooling_temperature_celsius"),
            "thermal_feasibility_note": "Any waterless/dry cooling change must preserve intake_avg_c and cooling COP.",
            "standard_units": {"daily": "litres/day", "annual": "m3/year", "wue": "L/kWh"},
        }

    if domain == "thermal":
        gen_kw = float(snapshot.get("waste_heat_generated_kw") or 0.0)
        rec_kw = float(snapshot.get("waste_heat_recovered_kw") or 0.0)
        gen_kwh_th = float(snapshot.get("waste_heat_generated_kwh_th") or 0.0)
        rec_kwh_th = float(snapshot.get("waste_heat_recovered_kwh_th") or 0.0)
        # Technical ceiling: 65% of IT thermal output is realistically capturable with liquid/warm-water loops
        tech_recoverable_kw = round(gen_kw * 0.65, 2)
        tech_recoverable_kwh_th = round(gen_kwh_th * 0.65, 2)
        unrecovered_potential_kwh_th = round(max(tech_recoverable_kwh_th - rec_kwh_th, 0.0), 2)
        return {
            "data_source": snapshot.get("data_source"),
            "reporting_period": period,
            "cooling_temperature_celsius": snapshot.get("cooling_temperature_celsius"),
            "baseline_heat_generated_kwh_th": gen_kwh_th,
            "technically_recoverable_heat_kwh_th": tech_recoverable_kwh_th,
            "baseline_heat_actually_recovered_kwh_th": rec_kwh_th,
            "unrecovered_recoverable_potential_kwh_th": unrecovered_potential_kwh_th,
            "waste_heat_generated_kw": gen_kw,
            "technically_recoverable_heat_kw": tech_recoverable_kw,
            "waste_heat_actually_recovered_kw": rec_kw,
            "waste_heat_generated_kwth": gen_kw,
            "technically_recoverable_heat_kwth": tech_recoverable_kw,
            "waste_heat_actually_recovered_kwth": rec_kw,
            "waste_heat_generated_mwh_th_year": snapshot.get("waste_heat_generated_mwh_th_year"),
            "waste_heat_recovered_mwh_th_year": snapshot.get("waste_heat_recovered_mwh_th_year"),
            "heat_recovery_rate_pct": snapshot.get("heat_recovery_rate_pct"),
            "standard_units": {"thermal_power": "kWth", "thermal_energy_daily": "kWh_th/day", "thermal_energy_annual": "MWh_th/year"},
        }

    if domain == "carbon":
        return {
            "data_source": snapshot.get("data_source"),
            "reporting_period": period,
            "electricity_energy_kwh": snapshot.get("electricity_energy_kwh"),
            "it_energy_kwh": snapshot.get("it_energy_kwh"),
            "carbon_emissions_kg_co2e": snapshot.get("carbon_emissions_kg_co2e"),
            "carbon_emissions_period_weighted_kg_co2e": snapshot.get("carbon_emissions_period_weighted_kg_co2e"),
            "carbon_emissions_tonnes_co2e_year": snapshot.get("carbon_emissions_tonnes_co2e_year"),
            "emissions_boundary": "Scope 2 market-based operational electricity",
            "grid_carbon_intensity_gco2_per_kwh": snapshot.get("grid_carbon_intensity"),
            "renewable_energy_share_pct": snapshot.get("renewable_energy_share"),
            "cue_kg_co2e_per_kwh": snapshot.get("cue_kg_co2e_per_kwh"),
            "standard_units": {"daily": "kg CO2e/day", "annual": "tonnes CO2e/year", "cue": "kg CO2e/kWh"},
        }

    # community
    rec_kw = float(snapshot.get("waste_heat_recovered_kw") or 0.0)
    exp_kw = float(snapshot.get("waste_heat_exported_kw") or 0.0)
    missing = snapshot.get("missing_fields", [])
    return {
        "data_source": snapshot.get("data_source"),
        "reporting_period": period,
        "waste_heat_recovered_kw": rec_kw,
        "waste_heat_exported_kw": exp_kw,
        "waste_heat_exported_kwh_th": snapshot.get("waste_heat_exported_kwh_th"),
        "water_volume_litres": snapshot.get("water_volume_litres"),
        "community_heat_demand_available": "community_heat_demand_profile" not in missing,
        "missing_data_limitation": (
            "Nearby community/district heating demand profile is not available in SQLite; "
            "deliverable heat cannot be assumed to equal 100% of recovered heat."
        ),
    }


def _extract_json_dict(raw: str) -> dict[str, Any] | None:
    try:
        start = raw.find("{")
        end = raw.rfind("}")
        if start != -1 and end != -1 and end > start:
            parsed = json.loads(raw[start : end + 1])
            if isinstance(parsed, dict):
                return parsed
    except Exception:
        pass
    return None


def _replace_short_refs_in_text(
    text: str,
    short_to_chunk_obj: dict[str, dict[str, Any]],
) -> str:
    """Replace any [E1] or [E2] shorthand in LLM prose with actual [Source: doc, Page N, chunk=id]."""
    def repl(match: re.Match[str]) -> str:
        key = match.group(1).upper()
        c = short_to_chunk_obj.get(key)
        if not c:
            return match.group(0)
        return f"[Source: {c['doc_name']}, Page {c['page_number']}, chunk={c['chunk_id']}]"

    return re.sub(r"\[?(E\d+)\]?", repl, text)


async def run_specialist_agent(
    domain: str,
    prompt: str,
    snapshot: dict[str, Any],
    retrieved_chunks: list[dict[str, Any]],
    intent: str = "",
    upstream_findings: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Run a domain specialist agent and return structured, evidence-validated output."""
    config = DOMAIN_CONFIGS[domain]
    domain_facts = build_domain_facts(domain, snapshot)

    short_to_chunk: dict[str, str] = {}
    short_to_chunk_obj: dict[str, dict[str, Any]] = {}
    evidence_lines: list[str] = []
    for idx, c in enumerate(retrieved_chunks[:4], start=1):
        ref = f"E{idx}"
        short_to_chunk[ref] = c["chunk_id"]
        short_to_chunk_obj[ref] = c
        evidence_lines.append(
            f"- [{ref}] chunk_id={c['chunk_id']} | [Source: {c['doc_name']}, Page {c['page_number']}] "
            f"(score={c['score']}): {c['text']}"
        )
    evidence_block = "\n".join(evidence_lines) if evidence_lines else "No RAG passages retrieved."

    upstream_block = (
        json.dumps(upstream_findings, indent=2)
        if upstream_findings
        else "None yet."
    )

    system = (
        f"You are strictly the {config['title']} Agent for EcoNexus AI.\n"
        f"Domain Focus: {config['focus']}\n"
        "STRICT RULES:\n"
        f"1. Analyze ONLY the {domain.upper()} domain using the deterministic {domain.upper()} operational facts provided (SIMULATED). "
        "Treat upstream findings ONLY as constraints; NEVER copy or restate Energy/Thermal summaries.\n"
        "2. Never invent numbers, units, targets, or document names. Use ONLY standard units "
        "(kW, kWh/day, kWh/year, kWth, kWh_th/day, MWh_th/year, litres/day, m3/year, kg CO2e/day, tonnes CO2e/year, L/kWh, kg CO2e/kWh) "
        "and NEVER convert or invent gallons/month, short tons, or ungrounded kW/kWh values.\n"
        "3. In 'analysis' and 'recommendations', cite documents as [Source: <doc_name>, Page <page_number>] (NEVER write [E1], [E2], [E3] in prose). "
        "Put the matching E1/E2 IDs in 'cited_chunk_ids'.\n"
        "4. Return ONLY valid JSON with keys:\n"
        '   - "analysis": concise 2-3 sentence technical assessment specific to your domain\n'
        '   - "recommendations": list of 1-3 specific actionable strings for your domain\n'
        '   - "cited_chunk_ids": list of evidence reference IDs (e.g. ["E1", "E2"]) from Retrieved Evidence (use [] if none apply)\n'
        '   - "constraints": list of operational/SLA/thermal constraints\n'
        '   - "dependencies": list of domain dependencies (e.g., ["thermal", "water"])\n'
        '   - "potential_conflicts": list of conflicts with other domains\n'
        '   - "limitations": list of data limitations'
    )

    user_msg = (
        f"Analysis ID: {snapshot.get('analysis_id')}\n"
        f"User Prompt: {prompt}\n"
        f"Objective: {intent}\n\n"
        f"Deterministic Operational Facts (SIMULATED):\n{json.dumps(domain_facts, indent=2)}\n\n"
        f"Upstream Agent Constraints:\n{upstream_block}\n\n"
        f"Retrieved Evidence:\n{evidence_block}"
    )

    raw = await generate_chat_completion(system, user_msg, temperature=0.1)
    parsed = _extract_json_dict(raw)

    if parsed:
        raw_ids = []
        for cid in parsed.get("cited_chunk_ids") or []:
            if isinstance(cid, str):
                cleaned = cid.strip().strip("[]")
                mapped = short_to_chunk.get(cleaned.upper(), cleaned)
                raw_ids.append({"chunk_id": mapped})
        valid_evidence, rejected_evidence = validate_citations(raw_ids, retrieved_chunks)
        analysis = _replace_short_refs_in_text(str(parsed.get("analysis") or raw), short_to_chunk_obj)
        recommendations = [
            _replace_short_refs_in_text(str(r), short_to_chunk_obj)
            for r in (parsed.get("recommendations") or [])
        ]
        constraints = [str(c) for c in (parsed.get("constraints") or [])]
        dependencies = [str(d) for d in (parsed.get("dependencies") or [])]
        potential_conflicts = [str(p) for p in (parsed.get("potential_conflicts") or [])]
        limitations = [str(l) for l in (parsed.get("limitations") or [])]
    else:
        valid_evidence = []
        rejected_evidence = []
        analysis = raw
        recommendations = []
        constraints = []
        dependencies = []
        potential_conflicts = []
        limitations = ["LLM returned unstructured text; structured fields defaulted."]

    return {
        "agent_id": f"{domain}_specialist",
        "domain": domain,
        "title": config["title"],
        "analysis_id": snapshot.get("analysis_id"),
        "deterministic_metrics": domain_facts,
        "analysis": analysis,
        "recommendations": recommendations,
        "evidence": valid_evidence,
        "rejected_citations": rejected_evidence,
        "evidence_quality": (
            "grounded" if valid_evidence else "telemetry_only_no_rag_citation"
        ),
        "constraints": constraints,
        "dependencies": dependencies,
        "potential_conflicts": potential_conflicts,
        "limitations": limitations,
    }
