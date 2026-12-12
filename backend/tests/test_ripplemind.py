from app.calculations.ripplemind import simulate_ripplemind_impact


def test_ripplemind_controlled_inputs_and_invariants():
    snapshot = {
        "analysis_id": "rm-ctrl-01",
        "data_source": "SQLite:SIMULATED",
        "reporting_period_hours": 24.0,
        "it_energy_kwh": 10000.0,
        "electricity_energy_kwh": 13000.0,
        "water_volume_litres": 8000.0,
        "renewable_energy_share": 50.0,
        "grid_carbon_intensity": 400.0,
        "waste_heat_recovered_kwh_th": 3000.0,
        "deferrable_load_kw": 10.0,
        "cooling_temperature_celsius": {"intake_avg_c": 22.0},
        "server_utilisation": {"avg_cpu_pct": 60.0},
        "servers": [{"status": "idle", "cpu_utilization_pct": 10.0}],
    }

    res = simulate_ripplemind_impact(
        snapshot, ["compute", "energy", "water", "thermal", "carbon", "community"]
    )
    assert res["status"] == "VALIDATED"
    assert res["validation_passed"] is True

    first = res["first_order_direct"]
    second = res["second_order_cascade"]
    third = res["third_order_community_annualized"]

    # Check CUE is separate from renewable share
    assert first["baseline_cue_kg_co2e_per_kwh"] == 0.26
    assert first["baseline_renewable_share_pct"] == 50.0
    assert first["projected_pue"] < first["baseline_pue"]
    assert second["recovery_system_energy_consumed_kwh"] > 0
    assert second["projected_heat_recovered_kwh_th"] <= second["technically_recoverable_heat_kwh_th"]
    assert third["estimated_cost_savings"] is None

    # Verify savings == baseline - projected for every calculation block
    for calc in res["calculations"]:
        assert abs(calc["savings"] - round(calc["baseline"] - calc["projected"], 4)) < 1e-3


def test_ripplemind_insufficient_data_does_not_fabricate():
    res = simulate_ripplemind_impact({"analysis_id": "rm-empty"}, ["energy"])
    assert res["status"] == "INSUFFICIENT_DATA"
    assert res["validation_passed"] is False
