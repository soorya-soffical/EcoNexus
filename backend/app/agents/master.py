"""Master Agent: intent extraction, domain routing, deep consistency validation, and grounded synthesis."""

import json
import re
from typing import Any

from app.calculations.metrics import (
    calculate_cue,
    calculate_scope2_emissions_kg,
    kg_day_to_tonnes_year,
    kwh_day_to_mwh_year,
    kwh_to_kw,
    litres_to_m3,
)
from app.rag.llm import generate_chat_completion

ALL_DOMAINS = ["compute", "energy", "water", "carbon", "thermal", "community"]


async def extract_intent_with_llm(prompt: str) -> str:
    """Use llama3.2:3b to summarize the user's operational/sustainability intent."""
    system = (
        "You are the Master Orchestrator of EcoNexus AI. "
        "Summarize the user's data center sustainability goal in 1 concise sentence."
    )
    return await generate_chat_completion(
        system_prompt=system,
        user_prompt=f"User prompt: {prompt}",
        temperature=0.1,
    )


async def classify_domains_with_llm(
    prompt: str,
    available_domains: list[str] | None = None,
) -> list[str]:
    """Classify which sustainability specialist domains are relevant to the prompt."""
    allowed = available_domains or ALL_DOMAINS
    system = (
        "You are a domain router for data center sustainability. "
        f"Available domains: {', '.join(allowed)}. "
        "Return ONLY a JSON array of relevant domain names from the available list."
    )
    raw = await generate_chat_completion(
        system_prompt=system,
        user_prompt=f"Prompt: {prompt}\nJSON array:",
        temperature=0.0,
    )
    try:
        start = raw.find("[")
        end = raw.rfind("]")
        if start != -1 and end != -1:
            parsed = json.loads(raw[start : end + 1])
            filtered = [d.lower() for d in parsed if isinstance(d, str) and d.lower() in allowed]
            if filtered:
                return list(dict.fromkeys(filtered))
    except Exception:
        pass
    return list(allowed)


def _audit_narrative_citations(
    narrative: str,
    retrieved_chunks: list[dict[str, Any]],
) -> tuple[bool, list[str]]:
    """Verify narrative has no placeholder citations and no unretrieved [Source: ...] docs."""
    issues: list[str] = []
    lower = narrative.lower()
    if "[insert" in lower or "insert source" in lower or "<doc_name>" in lower:
        issues.append("Narrative contains an unresolved citation placeholder.")

    allowed_docs = {str(c.get("doc_name", "")).lower() for c in retrieved_chunks if c.get("doc_name")}
    for match in re.finditer(r"\[Source:\s*([^,\]]+)", narrative, flags=re.IGNORECASE):
        cited_doc = match.group(1).strip().lower()
        if cited_doc not in allowed_docs:
            issues.append(f"Narrative cited unretrieved document '{match.group(1).strip()}'.")

    return len(issues) == 0, issues


def _audit_narrative_units(narrative: str) -> tuple[bool, list[str]]:
    """Reject non-standard units (gallons, short tons) in Master Agent narrative."""
    issues: list[str] = []
    lower = (narrative or "").lower()
    if re.search(r"\bgallons?\b", lower):
        issues.append("Narrative uses non-standard unit 'gallons' instead of 'litres/day' or 'm3/year'.")
    if re.search(r"\btons?\b", lower) and "tonnes" not in lower:
        issues.append("Narrative uses ambiguous 'tons' instead of metric 'tonnes CO2e/year'.")
    return len(issues) == 0, issues


def validate_pipeline_consistency(
    baseline: dict[str, Any],
    retrieved_chunks: list[dict[str, Any]],
    specialist_outputs: dict[str, dict[str, Any]],
    shared_memory: dict[str, Any] | None,
    negotiation_summary: dict[str, Any] | None,
    ripplemind_projection: dict[str, Any] | None,
    narrative: str = "",
) -> dict[str, Any]:
    """Run deep deterministic consistency, carbon arithmetic, and citation assertions."""
    flagged_issues: list[str] = []
    analysis_id = baseline.get("analysis_id")

    # 1. Same baseline across all agents
    agent_ids_match = all(
        (out.get("analysis_id") in {None, analysis_id})
        for out in specialist_outputs.values()
    )
    if shared_memory and shared_memory.get("analysis_id") not in {None, analysis_id}:
        agent_ids_match = False
        flagged_issues.append("Shared memory analysis_id does not match central baseline.")

    # 2. Units consistent (power kW vs energy kWh separated)
    hours = float(baseline.get("reporting_period_hours") or 24.0)
    p_kw = baseline.get("electricity_power_kw")
    e_kwh = baseline.get("electricity_energy_kwh")
    units_ok = (
        p_kw is not None
        and e_kwh is not None
        and baseline.get("water_volume_litres") is not None
        and (hours <= 1.0 or float(e_kwh) > float(p_kw))
        and float(baseline.get("pue") or 0.0) >= 1.0
    )
    if not units_ok:
        flagged_issues.append("Central baseline failed unit separation or PUE >= 1.0 check.")

    # 3. Citations traceable to retrieved_chunks
    retrieved_ids = {c.get("chunk_id") for c in retrieved_chunks if c.get("chunk_id")}
    rejected_total = sum(
        len(out.get("rejected_citations") or []) for out in specialist_outputs.values()
    )
    untraced = [
        ev.get("chunk_id")
        for out in specialist_outputs.values()
        for ev in (out.get("evidence") or [])
        if ev.get("chunk_id") not in retrieved_ids
    ]
    citations_ok = len(untraced) == 0 and rejected_total == 0
    if untraced:
        flagged_issues.append(f"Untraceable citations detected: {untraced}")
    if rejected_total > 0:
        flagged_issues.append(f"Filtered {rejected_total} fabricated LLM citation(s) from specialist outputs.")

    # 4. Narrative & specialist placeholder / fabricated citation check
    no_placeholders_ok, narrative_issues = _audit_narrative_citations(narrative, retrieved_chunks)
    flagged_issues.extend(narrative_issues)

    # Reject any remaining [E1], [E2], [E3] shorthand in specialist outputs or narrative
    e_ref_pattern = re.compile(r"\[E\d+\]")
    e_refs_found = bool(e_ref_pattern.search(narrative))
    for out in specialist_outputs.values():
        if e_ref_pattern.search(str(out.get("analysis", ""))):
            e_refs_found = True
        for rec in out.get("recommendations") or []:
            if e_ref_pattern.search(str(rec)):
                e_refs_found = True
    if e_refs_found:
        no_placeholders_ok = False
        flagged_issues.append("Unresolved [E#] citation placeholder detected in output.")

    # 4b. Cross-agent thermal baseline consistency check
    thermal_ok = True
    thermal_out = specialist_outputs.get("thermal")
    rm_second = (ripplemind_projection or {}).get("second_order_cascade") or {}
    if thermal_out and rm_second:
        t_facts = thermal_out.get("deterministic_metrics") or {}
        if (
            t_facts.get("baseline_heat_generated_kwh_th") is not None
            and rm_second.get("baseline_heat_generated_kwh_th") is not None
        ):
            if abs(float(t_facts["baseline_heat_generated_kwh_th"]) - float(rm_second["baseline_heat_generated_kwh_th"])) > 1.0:
                thermal_ok = False
                flagged_issues.append("Thermal Specialist baseline_heat_generated_kwh_th does not match RippleMind.")

    # 5. Independent Carbon, Thermal, & Unit Conversion Verification
    rm_first = (ripplemind_projection or {}).get("first_order_direct") or {}
    rm_third = (ripplemind_projection or {}).get("third_order_community_annualized") or {}
    rm_calcs = (ripplemind_projection or {}).get("calculations") or []
    rm_ok = bool(
        ripplemind_projection
        and ripplemind_projection.get("calculation_mode") == "deterministic_python"
        and ripplemind_projection.get("validation_passed") is True
        and all(abs(c["savings"] - round(c["baseline"] - c["projected"], 4)) < 1e-3 for c in rm_calcs)
    )
    if not rm_ok:
        flagged_issues.append("RippleMind arithmetic validation did not pass.")

    # Verify unit conversions (kW <-> kWh, daily <-> annual MWh/m3/tonnes)
    conversions_ok = True
    if p_kw is not None and e_kwh is not None:
        if abs(kwh_to_kw(float(e_kwh), hours) - float(p_kw)) > 0.05:
            conversions_ok = False
            flagged_issues.append("Baseline kWh / reporting_hours does not match electricity_power_kw.")
    if rm_first and rm_third:
        daily_scale = 24.0 / max(hours, 1.0)
        exp_mwh = kwh_day_to_mwh_year(float(rm_first.get("energy_saved_kwh_24h") or 0.0) * daily_scale, 365)
        exp_m3 = litres_to_m3(float(rm_first.get("water_saved_liters_24h") or 0.0) * daily_scale * 365.0)
        exp_tonnes = kg_day_to_tonnes_year(float(rm_first.get("scope2_saved_kgco2_24h") or 0.0) * daily_scale, 365)
        if abs(exp_mwh - float(rm_third.get("annual_energy_saved_mwh") or 0.0)) > 0.1:
            conversions_ok = False
            flagged_issues.append("Annualized energy savings (MWh/year) does not match daily kWh/day * 365 / 1000.")
        if abs(exp_m3 - float(rm_third.get("annual_water_saved_m3") or 0.0)) > 0.1:
            conversions_ok = False
            flagged_issues.append("Annualized water savings (m3/year) does not match daily litres/day * 365 / 1000.")
        if abs(exp_tonnes - float(rm_third.get("annual_carbon_saved_tonnes") or 0.0)) > 0.1:
            conversions_ok = False
            flagged_issues.append("Annualized carbon savings (tonnes CO2e/year) does not match daily kg CO2e/day * 365 / 1000.")

    narrative_units_ok, unit_issues = _audit_narrative_units(narrative)
    flagged_issues.extend(unit_issues)
    if not narrative_units_ok:
        conversions_ok = False

    carbon_ok = False
    if rm_first.get("projected_electricity_kwh_24h") is not None and rm_first.get("projected_it_kwh_24h"):
        base_s2_ok = True
        if rm_first.get("baseline_electricity_kwh_24h") is not None and rm_first.get("baseline_renewable_share_pct") is not None:
            recalc_base_s2 = calculate_scope2_emissions_kg(
                float(rm_first["baseline_electricity_kwh_24h"]),
                float(rm_first["grid_carbon_intensity_gco2_per_kwh"]),
                float(rm_first["baseline_renewable_share_pct"]),
            )
            base_s2_ok = abs(recalc_base_s2 - float(rm_first["baseline_scope2_kgco2_24h"])) < 0.05
        recalc_s2 = calculate_scope2_emissions_kg(
            float(rm_first["projected_electricity_kwh_24h"]),
            float(rm_first["grid_carbon_intensity_gco2_per_kwh"]),
            float(rm_first["projected_renewable_share_pct"]),
        )
        recalc_cue = calculate_cue(
            float(rm_first["projected_scope2_kgco2_24h"]),
            float(rm_first["projected_it_kwh_24h"]),
        )
        carbon_ok = (
            base_s2_ok
            and abs(recalc_s2 - float(rm_first["projected_scope2_kgco2_24h"])) < 0.05
            and abs(recalc_cue - float(rm_first["projected_cue_kg_co2e_per_kwh"])) < 1e-4
        )
    elif rm_ok:
        carbon_ok = True
    if not carbon_ok:
        flagged_issues.append("Independent Scope 2 / CUE recalculation did not match RippleMind output.")

    # 6. Conflicts resolved
    neg_status = (negotiation_summary or {}).get("status", "UNKNOWN")
    conflicts_ok = neg_status in {"RESOLVED", "NO_CONFLICTS"}
    if not conflicts_ok:
        flagged_issues.append(f"Negotiation status is {neg_status}.")

    # 7. Simulation assumptions & missing fields disclosed
    missing_fields = baseline.get("missing_fields") or []
    assumptions_visible = bool((ripplemind_projection or {}).get("assumptions"))
    if not assumptions_visible:
        flagged_issues.append("RippleMind assumptions metadata is missing.")

    checks = {
        "same_baseline": agent_ids_match,
        "units_consistent": units_ok,
        "unit_conversions_verified": conversions_ok,
        "thermal_baseline_consistent": thermal_ok,
        "citations_traceable": citations_ok,
        "no_placeholder_citations": no_placeholders_ok,
        "carbon_calculation_verified": carbon_ok,
        "ripplemind_validated": rm_ok,
        "conflicts_resolved": conflicts_ok,
        "assumptions_visible": assumptions_visible,
    }
    overall_valid = all(checks.values())
    return {
        "status": "ALL_CHECKS_PASSED" if overall_valid else "NEEDS_REVIEW",
        "overall_valid": overall_valid,
        "checks": checks,
        "missing_fields": list(missing_fields),
        "discrepancies": list(baseline.get("discrepancies") or []),
        "rejected_citations_filtered": rejected_total,
        "flagged_issues": flagged_issues,
    }


def _format_deterministic_appendix(
    baseline: dict[str, Any],
    ripplemind_projection: dict[str, Any] | None,
    retrieved_chunks: list[dict[str, Any]],
) -> str:
    """Append exact Baseline vs. RippleMind Projected figures and verified RAG citations."""
    rm_first = (ripplemind_projection or {}).get("first_order_direct") or {}
    rm_second = (ripplemind_projection or {}).get("second_order_cascade") or {}
    rm_third = (ripplemind_projection or {}).get("third_order_community_annualized") or {}

    lines = [
        "\n\n---",
        "### Verified Baseline vs. RippleMind Projected Comparison (SIMULATED, Deterministic Python)",
        "- **Configured Sustainability Target:** None configured (showing Baseline vs. RippleMind Projected only).",
        f"- **Electricity:** {rm_first.get('baseline_power_kw')} kW -> {rm_first.get('projected_power_kw')} kW | "
        f"{rm_first.get('baseline_electricity_kwh_24h', baseline.get('electricity_energy_kwh'))} kWh/day -> {rm_first.get('projected_electricity_kwh_24h')} kWh/day "
        f"(Saved: {rm_first.get('energy_saved_kwh_24h')} kWh/day; {rm_third.get('baseline_annual_electricity_mwh')} -> {rm_third.get('projected_annual_electricity_mwh')} MWh/year)",
        f"- **PUE:** {rm_first.get('baseline_pue')} -> {rm_first.get('projected_pue')} (dimensionless)",
        f"- **Water & WUE:** {baseline.get('water_volume_litres')} litres/day -> {rm_first.get('projected_water_liters_24h')} litres/day "
        f"(Saved: {rm_first.get('water_saved_liters_24h')} litres/day, {rm_third.get('annual_water_saved_m3')} m3/year) | "
        f"WUE: {rm_first.get('baseline_wue_l_per_kwh')} -> {rm_first.get('projected_wue_l_per_kwh')} L/kWh",
        f"- **Carbon (Scope 2, period-weighted comparison):** {rm_first.get('baseline_scope2_kgco2_24h')} kg CO2e/day -> {rm_first.get('projected_scope2_kgco2_24h')} kg CO2e/day "
        f"(Saved: {rm_first.get('scope2_saved_kgco2_24h')} kg CO2e/day, {rm_third.get('annual_carbon_saved_tonnes')} tonnes CO2e/year | "
        f"SQLite hourly-summed baseline: {rm_first.get('baseline_scope2_hourly_summed_kgco2_24h')} kg CO2e/day | "
        f"Grid CI: {rm_first.get('grid_carbon_intensity_gco2_per_kwh')} gCO2/kWh | Renewable: {rm_first.get('baseline_renewable_share_pct')}% -> {rm_first.get('projected_renewable_share_pct')}%)",
        f"- **CUE:** {rm_first.get('baseline_cue_kg_co2e_per_kwh')} -> {rm_first.get('projected_cue_kg_co2e_per_kwh')} kg CO2e/kWh (IT denominator: {rm_first.get('projected_it_kwh_24h')} kWh/day)",
        f"- **Waste Heat:** Generated {rm_second.get('projected_heat_generated_kwth')} kWth ({rm_second.get('projected_heat_generated_kwh_th')} kWh_th/day) | "
        f"Tech. Recoverable {rm_second.get('technically_recoverable_heat_kwth')} kWth ({rm_second.get('technically_recoverable_heat_kwh_th')} kWh_th/day) | "
        f"Projected Recovered {rm_second.get('projected_heat_recovered_kwth')} kWth ({rm_second.get('projected_heat_actually_recovered_kwh_th')} kWh_th/day, {rm_third.get('annual_useful_recovered_heat_mwh_th')} MWh_th/year) | "
        f"Recovery Pump Load {rm_second.get('recovery_system_energy_consumed_kwh')} kWh/day",
        f"- **Annualized Savings:** {rm_third.get('annual_energy_saved_kwh')} kWh/year ({rm_third.get('annual_energy_saved_mwh')} MWh/year), "
        f"{rm_third.get('annual_water_saved_m3')} m3/year, {rm_third.get('annual_carbon_saved_tonnes')} tonnes CO2e/year (Cost savings: N/A - tariffs missing)",
        "",
        "### Verified RAG Source Citations",
    ]
    if retrieved_chunks:
        for c in retrieved_chunks:
            lines.append(
                f"- [Source: {c['doc_name']}, Page {c['page_number']}] (chunk_id={c['chunk_id']}, similarity={c['score']})"
            )
    else:
        lines.append("- None (no RAG passages retrieved; all findings above are from SIMULATED operational telemetry).")

    return "\n".join(lines)


async def synthesize_final_recommendation(
    prompt: str,
    intent: str,
    retrieved_chunks: list[dict[str, Any]],
    specialist_outputs: dict[str, dict[str, Any]],
    negotiation_summary: dict[str, Any] | None = None,
    ripplemind_projection: dict[str, Any] | None = None,
    baseline: dict[str, Any] | None = None,
    shared_memory: dict[str, Any] | None = None,
) -> tuple[str, dict[str, Any]]:
    """Synthesize a grounded report, sanitize placeholders, and run deep consistency validation."""
    effective_baseline = baseline or {}
    evidence_text = (
        "\n".join(
            f"- [Source: {c['doc_name']}, Page {c['page_number']}] (chunk_id={c['chunk_id']}, score={c['score']}) {c['text']}"
            for c in retrieved_chunks[:8]
        )
        if retrieved_chunks
        else "No PDF evidence retrieved from ChromaDB."
    )

    specialist_text = "\n\n".join(
        f"### {out.get('title', domain.upper())}\n"
        f"Findings: {out.get('analysis', '')}\n"
        f"Recommendations: {json.dumps(out.get('recommendations', []))}\n"
        f"Evidence Citations: {json.dumps([{'doc_name': e.get('doc_name'), 'page_number': e.get('page_number'), 'chunk_id': e.get('chunk_id')} for e in (out.get('evidence') or [])])}"
        for domain, out in specialist_outputs.items()
    )

    rm_first = (ripplemind_projection or {}).get("first_order_direct") or {}
    rm_third = (ripplemind_projection or {}).get("third_order_community_annualized") or {}

    system = (
        "You are the Master Agent of EcoNexus AI. Produce a concise, technically accurate "
        "sustainability report.\n"
        "STRICT RULES:\n"
        "1. Label all operational telemetry as (SIMULATED).\n"
        "2. Distinguish BASELINE (starting values) from PROJECTED (RippleMind values). "
        "NEVER invent numbers, targets, or non-standard units (NEVER write 'gallons', 'tons per year', or ungrounded kW/kWh values like 500 kW or 1.35 PUE). "
        "Use ONLY the exact numbers and standard units (kW, kWh/day, kWh/year, kWth, kWh_th/day, MWh_th/year, litres/day, m3/year, kg CO2e/day, tonnes CO2e/year) from the Central Baseline and RippleMind Projection.\n"
        "3. NEVER write '[insert source]' or any placeholder. Cite ONLY exact "
        "[Source: <doc_name>, Page <page_number>] from Retrieved RAG Evidence, or state "
        "'(Operational telemetry inference)' when no PDF passage applies.\n"
        "4. Disclose missing community heat demand and tariff cost data."
    )

    user_prompt = (
        f"User Question: {prompt}\n"
        f"Objective: {intent}\n\n"
        f"Central Baseline (SIMULATED, {effective_baseline.get('reporting_period', '24h')}):\n"
        f"- Electricity: {effective_baseline.get('electricity_energy_kwh')} kWh (avg {effective_baseline.get('electricity_power_kw')} kW), PUE={effective_baseline.get('pue')}\n"
        f"- Water: {effective_baseline.get('water_volume_litres')} L ({effective_baseline.get('water_flow_litres_per_hour')} L/h), WUE={effective_baseline.get('wue_l_per_kwh')} L/kWh\n"
        f"- Carbon: {effective_baseline.get('carbon_emissions_kg_co2e')} kg CO2e, CUE={effective_baseline.get('cue_kg_co2e_per_kwh')} kg CO2e/kWh, Renewable={effective_baseline.get('renewable_energy_share')}%, Grid CI={effective_baseline.get('grid_carbon_intensity')} gCO2/kWh\n\n"
        f"RippleMind Deterministic Projection (SIMULATED, Configured Target: None):\n"
        f"- Electricity: {rm_first.get('baseline_electricity_kwh_24h')} -> {rm_first.get('projected_electricity_kwh_24h')} kWh/24h\n"
        f"- Renewable Share: {rm_first.get('baseline_renewable_share_pct')}% -> {rm_first.get('projected_renewable_share_pct')}%\n"
        f"- Scope 2 Carbon: {rm_first.get('baseline_scope2_kgco2_24h')} -> {rm_first.get('projected_scope2_kgco2_24h')} kg CO2e/24h\n"
        f"- PUE: {rm_first.get('baseline_pue')} -> {rm_first.get('projected_pue')} | WUE: {rm_first.get('baseline_wue_l_per_kwh')} -> {rm_first.get('projected_wue_l_per_kwh')} | CUE: {rm_first.get('baseline_cue_kg_co2e_per_kwh')} -> {rm_first.get('projected_cue_kg_co2e_per_kwh')}\n"
        f"- Annual Carbon Saved: {rm_third.get('annual_carbon_saved_tonnes')} tonnes CO2e/yr\n\n"
        f"Negotiation Decisions:\n{json.dumps((negotiation_summary or {}).get('agreed_strategy', ''))}\n\n"
        f"Retrieved RAG Evidence:\n{evidence_text}\n\n"
        f"Specialist Findings:\n{specialist_text}\n\n"
        "Structure your response with clear headings: Executive Summary, Identified Problems, "
        "Specialist & Negotiation Decisions, Prioritised Implementation Plan, Risks & Data Limitations."
    )

    narrative = await generate_chat_completion(
        system_prompt=system,
        user_prompt=user_prompt,
        temperature=0.1,
    )

    # Check narrative BEFORE appending deterministic appendix so placeholder detection is genuine
    consistency = validate_pipeline_consistency(
        baseline=effective_baseline,
        retrieved_chunks=retrieved_chunks,
        specialist_outputs=specialist_outputs,
        shared_memory=shared_memory,
        negotiation_summary=negotiation_summary,
        ripplemind_projection=ripplemind_projection,
        narrative=narrative,
    )

    full_report = narrative + _format_deterministic_appendix(
        effective_baseline, ripplemind_projection, retrieved_chunks
    )
    return full_report, consistency
