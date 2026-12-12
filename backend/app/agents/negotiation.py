"""Structured Cross-Domain Conflict Detection and Negotiation Engine."""

from typing import Any

from app.rag.llm import generate_chat_completion


def _collect_evidence(
    domains: list[str],
    specialist_outputs: dict[str, dict[str, Any]],
) -> list[dict[str, Any]]:
    seen: set[str] = set()
    items: list[dict[str, Any]] = []
    for d in domains:
        for ev in (specialist_outputs.get(d) or {}).get("evidence", []):
            cid = ev.get("chunk_id")
            if cid and cid not in seen:
                seen.add(cid)
                items.append(
                    {
                        "chunk_id": cid,
                        "doc_name": ev.get("doc_name"),
                        "page_number": ev.get("page_number"),
                        "score": ev.get("score"),
                    }
                )
    return items


def detect_and_resolve_conflicts(
    baseline: dict[str, Any],
    specialist_outputs: dict[str, dict[str, Any]],
) -> dict[str, Any]:
    """Deterministically detect cross-domain conflicts and evaluate alternatives against constraints."""
    required_keys = ["pue", "wue_l_per_kwh", "electricity_energy_kwh", "water_volume_litres"]
    missing_required = [k for k in required_keys if baseline.get(k) is None]
    if missing_required:
        return {
            "status": "NEEDS_MORE_DATA",
            "missing_required_fields": missing_required,
            "conflicts": [],
            "tradeoffs_identified": [],
            "agreed_strategy": (
                f"NEEDS_MORE_DATA: Missing required operational baseline fields: {', '.join(missing_required)}."
            ),
            "deferred_options": [],
            "priority_order": list(specialist_outputs.keys()),
        }

    pue = float(baseline["pue"])
    wue = float(baseline["wue_l_per_kwh"])
    temp_info = baseline.get("cooling_temperature_celsius") or {}
    intake_c = float(temp_info.get("intake_avg_c") or 22.0)
    cop = float(temp_info.get("cooling_cop_avg") or 4.0)
    deferrable_kw = float(baseline.get("deferrable_load_kw") or 0.0)
    heat_rec_kw = float(baseline.get("waste_heat_recovered_kw") or 0.0)
    heat_gen_kw = float(baseline.get("waste_heat_generated_kw") or 0.0)

    active_domains = set(specialist_outputs.keys())
    conflicts: list[dict[str, Any]] = []

    # Conflict 1: Energy Efficiency (PUE) vs. Water Conservation (WUE) & Dry Cooling Thermal Limits
    if ("water" in active_domains and ("energy" in active_domains or "thermal" in active_domains)) or (
        wue > 0.5 and pue > 1.2
    ):
        alt_a = {
            "id": "ALT_EVAPORATIVE",
            "name": "Increase evaporative cooling to minimize PUE",
            "energy_effect": "Lowers chiller electrical load",
            "water_effect": f"Increases water consumption above current WUE={wue} L/kWh",
        }
        alt_b = {
            "id": "ALT_DRY_AIR",
            "name": "Switch fully to dry air-side cooling",
            "energy_effect": "Increases fan/compressor power if ambient/intake exceeds 24C",
            "water_effect": "Eliminates evaporative water loss",
        }
        alt_c = {
            "id": "ALT_DIRECT_LIQUID_HYBRID",
            "name": "Closed-loop direct-to-chip liquid cooling + capped evaporative trim",
            "energy_effect": "Reduces chiller lift and fan power while keeping COP stable",
            "water_effect": "Substantially lowers evaporative WUE without breaching thermal limits",
        }

        if intake_c >= 24.0 or cop < 4.2:
            selected = alt_c["name"]
            reason = (
                f"Current average intake temperature ({intake_c} C) and cooling COP ({cop}) make "
                f"pure dry cooling thermally risky, while WUE ({wue} L/kWh) makes pure evaporative "
                "expansion unsustainable. Closed-loop liquid cooling satisfies both constraints."
            )
            rejected = [
                {"option": alt_a["name"], "reason": f"Worsens WUE ({wue} L/kWh) in water-constrained operation."},
                {"option": alt_b["name"], "reason": f"Risks exceeding thermal envelope at intake_avg_c={intake_c} C."},
            ]
        else:
            selected = alt_b["name"] if wue > 0.8 else alt_c["name"]
            reason = (
                f"With moderate intake temperature ({intake_c} C) and WUE={wue} L/kWh, "
                "prioritizing water-saving closed-loop/dry economization preserves thermal margin."
            )
            rejected = [
                {"option": alt_a["name"], "reason": "Unnecessary water withdrawal given available thermal headroom."}
            ]

        conflicts.append(
            {
                "conflict_id": "CONF-WATER-ENERGY-01",
                "title": "Cooling Energy Efficiency vs. Water Conservation & Thermal Limits",
                "agents_involved": ["energy_specialist", "water_specialist", "thermal_specialist"],
                "competing_recommendations": {
                    "energy_specialist": "Minimize PUE by reducing mechanical chiller power.",
                    "water_specialist": f"Reduce WUE from {wue} L/kWh by curbing evaporative water loss.",
                    "thermal_specialist": f"Maintain intake_avg_c ({intake_c} C) and cooling COP ({cop}) within safe bounds.",
                },
                "supporting_operational_measurements": {
                    "pue": pue,
                    "wue_l_per_kwh": wue,
                    "intake_avg_c": intake_c,
                    "cooling_cop_avg": cop,
                },
                "supporting_rag_evidence": _collect_evidence(["energy", "water", "thermal"], specialist_outputs),
                "constraints": [
                    "Intake air/coolant must remain within ASHRAE thermal limits",
                    f"Current WUE={wue} L/kWh must not increase",
                ],
                "available_alternatives": [alt_a, alt_b, alt_c],
                "selected_decision": selected,
                "reason_for_selection": reason,
                "rejected_alternatives": rejected,
                "residual_risks": [
                    "Retrofit capex and rack-level cold-plate plumbing downtime during phased rollout."
                ],
            }
        )

    # Conflict 2: Workload Consolidation / Deferral vs. Performance SLA
    if "compute" in active_domains and ("energy" in active_domains or "carbon" in active_domains):
        comp_facts = (specialist_outputs.get("compute") or {}).get("deterministic_metrics") or {}
        underutil_count = len(comp_facts.get("underutilized_servers") or [])
        conflicts.append(
            {
                "conflict_id": "CONF-COMPUTE-SLA-02",
                "title": "Workload Consolidation & Carbon-Aware Deferral vs. SLA Reliability",
                "agents_involved": ["compute_specialist", "energy_specialist", "carbon_specialist"],
                "competing_recommendations": {
                    "compute_specialist": f"Consolidate {underutil_count} underutilized/idle nodes while protecting high-priority SLAs.",
                    "carbon_specialist": f"Shift {deferrable_kw} kW of deferrable load to lower-carbon grid windows.",
                },
                "supporting_operational_measurements": {
                    "deferrable_load_kw": deferrable_kw,
                    "underutilized_server_count": underutil_count,
                    "grid_carbon_intensity": baseline.get("grid_carbon_intensity"),
                },
                "supporting_rag_evidence": _collect_evidence(["compute", "energy", "carbon"], specialist_outputs),
                "constraints": [
                    "High-priority INFERENCE and WEB_SERVICE workloads cannot be deferred",
                    "Maintain N+1 server failover headroom",
                ],
                "available_alternatives": [
                    {"id": "ALT_ALL_SHIFT", "name": "Defer all batch + inference workloads"},
                    {"id": "ALT_DEFERRABLE_ONLY", "name": "Defer only flagged is_deferrable=True workloads & consolidate idle CPU nodes"},
                ],
                "selected_decision": "Defer only flagged is_deferrable=True workloads & consolidate idle CPU nodes",
                "reason_for_selection": (
                    f"Shifts {deferrable_kw} kW of low/medium-priority batch/training jobs without violating "
                    "high-priority inference SLAs."
                ),
                "rejected_alternatives": [
                    {"option": "Defer all batch + inference workloads", "reason": "Violates real-time inference SLA."}
                ],
                "residual_risks": ["Delayed completion window for medium-priority AI training jobs."],
            }
        )

    # Conflict 3: Waste Heat Recovery vs. Pumping Overhead & Missing Community Demand
    if "thermal" in active_domains and ("community" in active_domains or "energy" in active_domains):
        missing_fields = baseline.get("missing_fields") or []
        demand_missing = "community_heat_demand_profile" in missing_fields
        conflicts.append(
            {
                "conflict_id": "CONF-HEAT-COMMUNITY-03",
                "title": "Waste Heat Recovery Expansion vs. Pumping Energy & Unverified Demand",
                "agents_involved": ["thermal_specialist", "community_specialist", "energy_specialist"],
                "competing_recommendations": {
                    "thermal_specialist": f"Increase capture above current {heat_rec_kw} kW recovered (of {heat_gen_kw} kW generated).",
                    "community_specialist": "Export recovered thermal energy to district heating, subject to verified local demand.",
                },
                "supporting_operational_measurements": {
                    "waste_heat_generated_kw": heat_gen_kw,
                    "waste_heat_recovered_kw": heat_rec_kw,
                    "waste_heat_exported_kw": baseline.get("waste_heat_exported_kw"),
                },
                "supporting_rag_evidence": _collect_evidence(["thermal", "community", "energy"], specialist_outputs),
                "constraints": [
                    "Heat recovery loop pump/heat-pump power must not negate net energy savings",
                    "Community heat demand profile is missing in SQLite" if demand_missing else "Match seasonal demand",
                ],
                "available_alternatives": [
                    {"id": "ALT_FULL_EXPORT", "name": "Assume 100% of recovered heat is exported to district grid"},
                    {"id": "ALT_CONSERVATIVE_RECOVERY", "name": "Expand internal liquid-loop heat capture conservatively and audit local district demand first"},
                ],
                "selected_decision": "Expand internal liquid-loop heat capture conservatively and audit local district demand first",
                "reason_for_selection": (
                    "Prevents overstating community carbon offsets where local district heating demand data is unavailable."
                    if demand_missing
                    else "Matches realistic seasonal heat offtake."
                ),
                "rejected_alternatives": [
                    {
                        "option": "Assume 100% of recovered heat is exported to district grid",
                        "reason": "Unverified community heat demand and heat-exchanger distribution losses.",
                    }
                ],
                "residual_risks": ["Requires municipal/industrial offtake agreement before heat-pump capex."],
            }
        )

    tradeoffs = [c["title"] for c in conflicts]
    deferred = [r["option"] for c in conflicts for r in c["rejected_alternatives"]]
    agreed = (
        " | ".join(f"{c['conflict_id']}: {c['selected_decision']}" for c in conflicts)
        if conflicts
        else "No cross-domain conflicts detected among active specialists."
    )

    return {
        "status": "RESOLVED" if conflicts else "NO_CONFLICTS",
        "conflicts": conflicts,
        "tradeoffs_identified": tradeoffs,
        "agreed_strategy": agreed,
        "deferred_options": deferred,
        "priority_order": list(specialist_outputs.keys()),
    }


async def run_negotiation_engine(
    prompt: str,
    shared_memory: dict[str, Any],
    specialist_outputs: dict[str, dict[str, Any]],
    baseline: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Run deterministic conflict detection/resolution, optionally adding a concise LLM summary."""
    effective_baseline = baseline or shared_memory.get("baseline_kpis") or {}
    resolution = detect_and_resolve_conflicts(effective_baseline, specialist_outputs)

    if resolution["status"] == "RESOLVED" and resolution["conflicts"]:
        try:
            summary_prompt = (
                f"User Question: {prompt}\n"
                f"Resolved Decisions:\n{resolution['agreed_strategy']}\n"
                "Write a 2-sentence executive summary of these exact resolved decisions without changing any decision or inventing numbers."
            )
            llm_summary = await generate_chat_completion(
                system_prompt="You are the EcoNexus Negotiation Summarizer. Summarize ONLY the provided resolved decisions.",
                user_prompt=summary_prompt,
                temperature=0.1,
            )
            if llm_summary:
                resolution["executive_summary"] = llm_summary
        except Exception:
            pass

    return resolution
