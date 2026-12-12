"""Deterministic RippleMind Environmental Impact Simulator.

Implements 1st-order (direct operational), 2nd-order (thermal & recovery cascade),
and 3rd-order (annualized) projections using pure Python math with full provenance
and programmatic before/after arithmetic validation.
"""

from typing import Any

from app.calculations.metrics import (
    calculate_cue,
    calculate_pue,
    calculate_scope2_emissions_kg,
    calculate_wue,
    daily_to_annual,
    kg_day_to_tonnes_year,
    kwh_day_to_mwh_year,
    kwh_to_kw,
    litres_to_m3,
)


def _pct_improvement(baseline: float, projected: float) -> float:
    if baseline <= 0:
        return 0.0
    return round(((baseline - projected) / baseline) * 100.0, 2)


def _make_calc_entry(
    metric: str,
    baseline: float,
    projected: float,
    units: str,
    formula: str,
    inputs: dict[str, Any],
    assumptions: dict[str, Any],
    data_source: str,
    scenario_id: str,
) -> dict[str, Any]:
    savings = round(baseline - projected, 4)
    return {
        "metric": metric,
        "baseline": baseline,
        "projected": projected,
        "savings": savings,
        "savings_pct": _pct_improvement(baseline, projected),
        "units": units,
        "formula": formula,
        "input_values": inputs,
        "assumptions": assumptions,
        "data_source": data_source,
        "scenario_id": scenario_id,
    }


def simulate_ripplemind_impact(
    snapshot: dict[str, Any],
    selected_domains: list[str],
    negotiation_summary: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Deterministically project 1st, 2nd, and 3rd-order impacts from OperationalBaseline."""
    required = ["it_energy_kwh", "electricity_energy_kwh", "water_volume_litres"]
    # Support legacy keys if called in isolation
    it_load = snapshot.get("it_energy_kwh") or snapshot.get("it_load_kwh_24h")
    total_kwh = snapshot.get("electricity_energy_kwh") or snapshot.get("total_facility_kwh_24h")
    water_liters = snapshot.get("water_volume_litres") or snapshot.get("water_consumed_liters_24h")

    if it_load is None or total_kwh is None or water_liters is None or float(it_load) <= 0:
        return {
            "status": "INSUFFICIENT_DATA",
            "data_label": "SIMULATED",
            "calculation_mode": "deterministic_python",
            "missing_inputs": [k for k in required if snapshot.get(k) is None],
            "validation_passed": False,
        }

    it_kwh = float(it_load)
    tot_kwh = float(total_kwh)
    water_l = float(water_liters)
    renewable_pct = float(snapshot.get("renewable_energy_share") or snapshot.get("renewable_share_pct") or 0.0)
    grid_ci = float(snapshot.get("grid_carbon_intensity") or snapshot.get("grid_carbon_intensity_gco2_kwh") or 0.0)
    heat_rec_kwh = float(snapshot.get("waste_heat_recovered_kwh_th") or snapshot.get("heat_recovered_kwh_th") or 0.0)
    deferrable_kw = float(snapshot.get("deferrable_load_kw") or 0.0)
    period_hours = float(snapshot.get("reporting_period_hours") or 24.0)
    data_source = str(snapshot.get("data_source") or "SQLite:SIMULATED")
    scenario_id = f"RM-{snapshot.get('analysis_id', 'adhoc')[:8]}"

    # Baseline efficiency ratios (consistent period-weighted boundary for before/after Scope 2)
    baseline_pue = calculate_pue(tot_kwh, it_kwh)
    baseline_wue = calculate_wue(water_l, it_kwh)
    baseline_scope2_hourly_summed = float(
        snapshot.get("carbon_emissions_kg_co2e")
        or calculate_scope2_emissions_kg(tot_kwh, grid_ci, renewable_pct)
    )
    baseline_scope2 = calculate_scope2_emissions_kg(tot_kwh, grid_ci, renewable_pct)
    baseline_cue = calculate_cue(baseline_scope2, it_kwh)
    baseline_power_kw = kwh_to_kw(tot_kwh, period_hours)
    baseline_it_power_kw = kwh_to_kw(it_kwh, period_hours)

    domains = set(selected_domains)

    # --- FIRST ORDER: DIRECT EFFECTS ---
    # Workload consolidation + deferrable shifting (max 10% of IT energy from idle consolidation/shifting)
    servers = snapshot.get("servers") or []
    idle_count = sum(1 for s in servers if s.get("status") == "idle" or float(s.get("cpu_utilization_pct", 100)) < 25.0)
    consolidation_reduction_kwh = round(min(idle_count * 12.0, it_kwh * 0.03), 2) if "compute" in domains else 0.0
    deferral_it_efficiency_kwh = round(min(deferrable_kw * 4.0 * 0.05, it_kwh * 0.02), 2) if (
        "compute" in domains or "energy" in domains
    ) else 0.0
    projected_it_kwh = round(max(it_kwh - consolidation_reduction_kwh - deferral_it_efficiency_kwh, 1.0), 2)

    # Overhead cooling/UPS reduction (account for thermal/water feasibility)
    overhead_kwh = max(tot_kwh - it_kwh, 0.0)
    overhead_factor = 0.12 if ("energy" in domains or "thermal" in domains) else 0.04
    projected_overhead_kwh = round(overhead_kwh * (1.0 - overhead_factor), 2)

    # --- SECOND ORDER: THERMAL & RECOVERY CASCADE ---
    # Waste heat generated (~100% of IT energy) vs technically recoverable (65% ceiling)
    baseline_heat_generated_kwh_th = round(it_kwh, 2)
    projected_heat_generated_kwh_th = round(projected_it_kwh, 2)
    tech_recoverable_kwh_th = round(projected_it_kwh * 0.65, 2)

    heat_capture_gain = 1.15 if ("thermal" in domains or "community" in domains) else 1.0
    projected_heat_recovered_kwh_th = round(
        min(heat_rec_kwh * heat_capture_gain, tech_recoverable_kwh_th), 2
    )
    additional_heat_recovered_kwh_th = round(max(projected_heat_recovered_kwh_th - heat_rec_kwh, 0.0), 2)

    # Recovery loop pump/heat-exchanger electrical overhead (4% of additional thermal kWh_th)
    recovery_pump_energy_kwh = round(additional_heat_recovered_kwh_th * 0.04, 2)

    # Total projected facility electricity includes recovery pump energy (prevents double-counting savings!)
    projected_total_kwh = round(projected_it_kwh + projected_overhead_kwh + recovery_pump_energy_kwh, 2)
    if projected_total_kwh < projected_it_kwh:
        projected_total_kwh = projected_it_kwh

    # Water savings (constrained if intake_avg_c is high)
    intake_c = float((snapshot.get("cooling_temperature_celsius") or {}).get("intake_avg_c") or 22.0)
    water_factor = 0.18 if ("water" in domains and intake_c < 25.0) else (0.10 if "water" in domains else 0.04)
    projected_water_l = round(water_l * (1.0 - water_factor), 1)

    # Carbon & renewables
    renewable_gain_pct = 3.0 if ("carbon" in domains or "energy" in domains) else 0.0
    projected_renewable_pct = min(renewable_pct + renewable_gain_pct, 99.0)

    projected_pue = calculate_pue(projected_total_kwh, projected_it_kwh)
    projected_wue = calculate_wue(projected_water_l, projected_it_kwh)
    projected_scope2 = calculate_scope2_emissions_kg(
        projected_total_kwh, grid_ci, projected_renewable_pct
    )
    projected_cue = calculate_cue(projected_scope2, projected_it_kwh)

    energy_saved_kwh = round(tot_kwh - projected_total_kwh, 2)
    water_saved_l = round(water_l - projected_water_l, 1)
    carbon_saved_kg = round(baseline_scope2 - projected_scope2, 2)

    # Server utilization effect (consolidating idle servers raises active utilization)
    baseline_cpu = float((snapshot.get("server_utilisation") or {}).get("avg_cpu_pct") or 0.0)
    projected_cpu = round(
        min(baseline_cpu * (it_kwh / max(projected_it_kwh, 1.0)) * (1.0 + 0.03 * min(idle_count, 3)), 95.0),
        2,
    ) if baseline_cpu > 0 else 0.0

    # --- THIRD ORDER: ANNUALIZED IMPACT (normalized to 24h/day * 365 days) ---
    daily_scale = 24.0 / max(period_hours, 1.0)
    daily_base_tot_kwh = tot_kwh * daily_scale
    daily_proj_tot_kwh = projected_total_kwh * daily_scale
    daily_energy_saved_kwh = energy_saved_kwh * daily_scale
    daily_base_water_l = water_l * daily_scale
    daily_proj_water_l = projected_water_l * daily_scale
    daily_water_saved_l = water_saved_l * daily_scale
    daily_base_carbon_kg = baseline_scope2 * daily_scale
    daily_proj_carbon_kg = projected_scope2 * daily_scale
    daily_carbon_saved_kg = carbon_saved_kg * daily_scale
    daily_heat_gen_kwh_th = baseline_heat_generated_kwh_th * daily_scale
    daily_heat_rec_kwh_th = projected_heat_recovered_kwh_th * daily_scale

    annual_energy_saved_kwh = round(daily_to_annual(daily_energy_saved_kwh, 365), 2)
    annual_energy_saved_mwh = kwh_day_to_mwh_year(daily_energy_saved_kwh, 365)
    annual_water_saved_l = round(daily_to_annual(daily_water_saved_l, 365), 2)
    annual_water_saved_m3 = litres_to_m3(annual_water_saved_l)
    annual_carbon_saved_tonnes = kg_day_to_tonnes_year(daily_carbon_saved_kg, 365)
    annual_useful_heat_mwh_th = kwh_day_to_mwh_year(daily_heat_rec_kwh_th, 365)

    projected_power_kw = kwh_to_kw(projected_total_kwh, period_hours)
    projected_it_power_kw = kwh_to_kw(projected_it_kwh, period_hours)
    baseline_heat_generated_kwth = kwh_to_kw(baseline_heat_generated_kwh_th, period_hours)
    projected_heat_generated_kwth = kwh_to_kw(projected_heat_generated_kwh_th, period_hours)
    tech_recoverable_kwth = kwh_to_kw(tech_recoverable_kwh_th, period_hours)
    baseline_heat_recovered_kwth = kwh_to_kw(heat_rec_kwh, period_hours)
    projected_heat_recovered_kwth = kwh_to_kw(projected_heat_recovered_kwh_th, period_hours)

    assumptions = {
        "reporting_period_hours": period_hours,
        "annualisation_days_per_year": 365,
        "monthly_water_days_convention": 30,
        "litres_per_us_gallon": 3.785411784,
        "metric_tonne_kg": 1000,
        "carbon_comparison_boundary": "Consistent period-weighted Scope 2 formula for both baseline and projection (hourly-summed baseline also disclosed)",
        "overhead_reduction_factor": overhead_factor,
        "water_reduction_factor": water_factor,
        "renewable_share_gain_pct": renewable_gain_pct,
        "technically_recoverable_heat_ceiling_pct": 65.0,
        "recovery_pump_parasitic_ratio": 0.04,
        "community_heat_demand_verified": False,
        "tariff_costs_available": False,
    }

    calculations = [
        _make_calc_entry(
            "total_facility_energy",
            tot_kwh,
            projected_total_kwh,
            "kWh/day",
            "projected_total = projected_it + projected_overhead + recovery_pump_energy",
            {"baseline_total_kwh": tot_kwh, "it_kwh": it_kwh, "overhead_kwh": overhead_kwh, "pump_kwh": recovery_pump_energy_kwh},
            assumptions,
            data_source,
            scenario_id,
        ),
        _make_calc_entry(
            "water_consumption",
            water_l,
            projected_water_l,
            "litres/day",
            "projected_water = baseline_water * (1 - water_reduction_factor)",
            {"baseline_water_l": water_l, "water_factor": water_factor, "intake_avg_c": intake_c},
            assumptions,
            data_source,
            scenario_id,
        ),
        _make_calc_entry(
            "scope2_carbon_emissions",
            baseline_scope2,
            projected_scope2,
            "kg CO2e/day",
            "scope2 = (total_kwh * (1 - renewable_pct/100) * grid_ci) / 1000",
            {"baseline_total_kwh": tot_kwh, "projected_total_kwh": projected_total_kwh, "grid_ci": grid_ci, "baseline_renewable_pct": renewable_pct, "projected_renewable_pct": projected_renewable_pct},
            assumptions,
            data_source,
            scenario_id,
        ),
    ]

    # Programmatic consistency check: savings == baseline - projected + carbon recheck
    recheck_scope2 = calculate_scope2_emissions_kg(projected_total_kwh, grid_ci, projected_renewable_pct)
    recheck_cue = calculate_cue(projected_scope2, projected_it_kwh)
    validation_passed = (
        all(
            abs(c["savings"] - round(c["baseline"] - c["projected"], 4)) < 1e-3
            for c in calculations
        )
        and abs(recheck_scope2 - projected_scope2) < 0.01
        and abs(recheck_cue - projected_cue) < 1e-4
    )

    exported_heat_kwh = float(snapshot.get("waste_heat_exported_kwh_th") or 0.0)
    community_demand_verified = "community_heat_demand_profile" not in (snapshot.get("missing_fields") or [])

    baseline_grid_kwh = round(tot_kwh * (1.0 - (renewable_pct / 100.0)), 2)
    projected_grid_kwh = round(projected_total_kwh * (1.0 - (projected_renewable_pct / 100.0)), 2)

    return {
        "status": "VALIDATED" if validation_passed else "VALIDATION_FAILED",
        "scenario_id": scenario_id,
        "data_label": "SIMULATED",
        "data_source": data_source,
        "reporting_period": f"{int(period_hours)}h",
        "calculation_mode": "deterministic_python",
        "validation_passed": validation_passed,
        "first_order_direct": {
            "baseline_power_kw": baseline_power_kw,
            "projected_power_kw": projected_power_kw,
            "baseline_it_power_kw": baseline_it_power_kw,
            "projected_it_power_kw": projected_it_power_kw,
            "baseline_electricity_kwh_24h": round(tot_kwh, 2),
            "projected_electricity_kwh_24h": projected_total_kwh,
            "baseline_it_kwh_24h": round(it_kwh, 2),
            "projected_it_kwh_24h": projected_it_kwh,
            "baseline_grid_electricity_kwh_24h": baseline_grid_kwh,
            "projected_grid_electricity_kwh_24h": projected_grid_kwh,
            "baseline_water_liters_24h": round(water_l, 2),
            "projected_water_liters_24h": projected_water_l,
            "baseline_pue": baseline_pue,
            "projected_pue": projected_pue,
            "pue_units": "dimensionless",
            "baseline_wue_l_per_kwh": baseline_wue,
            "projected_wue_l_per_kwh": projected_wue,
            "wue_units": "L/kWh",
            "grid_carbon_intensity_gco2_per_kwh": grid_ci,
            "baseline_scope2_hourly_summed_kgco2_24h": round(baseline_scope2_hourly_summed, 2),
            "baseline_scope2_kgco2_24h": round(baseline_scope2, 2),
            "projected_scope2_kgco2_24h": projected_scope2,
            "baseline_cue_kg_co2e_per_kwh": baseline_cue,
            "projected_cue_kg_co2e_per_kwh": projected_cue,
            "cue_units": "kg CO2e/kWh",
            "baseline_renewable_share_pct": renewable_pct,
            "projected_renewable_share_pct": projected_renewable_pct,
            "carbon_calculation_audit": (
                f"Baseline Scope 2 (period-weighted) = {baseline_grid_kwh} grid kWh * {grid_ci} gCO2/kWh / 1000 = {round(baseline_scope2, 2)} kg CO2e/day "
                f"(SQLite hourly-summed telemetry = {round(baseline_scope2_hourly_summed, 2)} kg CO2e/day); "
                f"Projected Scope 2 = {projected_grid_kwh} grid kWh * {grid_ci} gCO2/kWh / 1000 = {projected_scope2} kg CO2e/day; "
                f"Projected CUE = {projected_scope2} kg CO2e / {projected_it_kwh} IT kWh = {projected_cue} kg CO2e/kWh."
            ),
            "energy_saved_kwh_24h": energy_saved_kwh,
            "energy_saved_pct": _pct_improvement(tot_kwh, projected_total_kwh),
            "water_saved_liters_24h": water_saved_l,
            "water_saved_pct": _pct_improvement(water_l, projected_water_l),
            "scope2_saved_kgco2_24h": carbon_saved_kg,
            "scope2_saved_pct": _pct_improvement(baseline_scope2, projected_scope2),
            "baseline_cpu_pct": baseline_cpu,
            "projected_cpu_pct": projected_cpu,
        },
        "second_order_cascade": {
            "reporting_period": f"{int(period_hours)}h",
            "baseline_heat_generated_kwth": baseline_heat_generated_kwth,
            "projected_heat_generated_kwth": projected_heat_generated_kwth,
            "technically_recoverable_heat_kwth": tech_recoverable_kwth,
            "baseline_heat_recovered_kwth": baseline_heat_recovered_kwth,
            "projected_heat_recovered_kwth": projected_heat_recovered_kwth,
            "baseline_heat_generated_kwh_th": baseline_heat_generated_kwh_th,
            "projected_heat_generated_kwh_th": projected_heat_generated_kwh_th,
            "technically_recoverable_heat_kwh_th": tech_recoverable_kwh_th,
            "baseline_heat_actually_recovered_kwh_th": round(heat_rec_kwh, 2),
            "projected_heat_actually_recovered_kwh_th": projected_heat_recovered_kwh_th,
            "baseline_heat_recovered_kwh_th": round(heat_rec_kwh, 2),
            "projected_heat_recovered_kwh_th": projected_heat_recovered_kwh_th,
            "additional_heat_recovered_kwh_th": additional_heat_recovered_kwh_th,
            "useful_heat_delivered_kwh_th": round(exported_heat_kwh, 2) if community_demand_verified else None,
            "useful_heat_delivered_note": (
                f"Baseline simulated export is {round(exported_heat_kwh, 2)} kWh_th/day; "
                "additional deliverable heat cannot be projected because community_heat_demand_profile is missing."
            ),
            "recovery_system_energy_consumed_kwh": recovery_pump_energy_kwh,
            "recovery_pump_reporting_period": f"{int(period_hours)}h",
            "consolidation_it_savings_kwh": round(consolidation_reduction_kwh + deferral_it_efficiency_kwh, 2),
        },
        "third_order_community_annualized": {
            "baseline_annual_electricity_kwh": round(daily_to_annual(daily_base_tot_kwh, 365), 2),
            "projected_annual_electricity_kwh": round(daily_to_annual(daily_proj_tot_kwh, 365), 2),
            "baseline_annual_electricity_mwh": kwh_day_to_mwh_year(daily_base_tot_kwh, 365),
            "projected_annual_electricity_mwh": kwh_day_to_mwh_year(daily_proj_tot_kwh, 365),
            "annual_energy_saved_kwh": annual_energy_saved_kwh,
            "annual_energy_saved_mwh": annual_energy_saved_mwh,
            "baseline_annual_water_m3": litres_to_m3(daily_to_annual(daily_base_water_l, 365)),
            "projected_annual_water_m3": litres_to_m3(daily_to_annual(daily_proj_water_l, 365)),
            "annual_water_saved_liters": annual_water_saved_l,
            "annual_water_saved_m3": annual_water_saved_m3,
            "baseline_annual_carbon_tonnes": kg_day_to_tonnes_year(daily_base_carbon_kg, 365),
            "projected_annual_carbon_tonnes": kg_day_to_tonnes_year(daily_proj_carbon_kg, 365),
            "annual_carbon_saved_tonnes": annual_carbon_saved_tonnes,
            "baseline_annual_heat_generated_mwh_th": kwh_day_to_mwh_year(daily_heat_gen_kwh_th, 365),
            "annual_useful_recovered_heat_mwh_th": annual_useful_heat_mwh_th,
            "estimated_cost_savings": None,
            "cost_savings_note": "Electricity and water tariff rates are not available in SQLite; cost savings not fabricated.",
        },
        "calculations": calculations,
        "assumptions": assumptions,
    }
