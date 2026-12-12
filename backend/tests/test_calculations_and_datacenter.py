import pytest
from fastapi.testclient import TestClient

from app.auth.firebase import get_current_user
from app.calculations.metrics import (
    calculate_heat_recovery_rate_pct,
    calculate_pue,
    calculate_scope2_emissions_kg,
    calculate_wue,
)
from app.calculations.ripplemind import simulate_ripplemind_impact
from app.db.seed import seed_simulated_datacenter
from app.main import app


def test_deterministic_environmental_metrics():
    assert calculate_pue(1250.0, 1000.0) == 1.25
    assert calculate_wue(640.0, 1000.0) == 0.64
    assert calculate_scope2_emissions_kg(1000.0, 400.0, 50.0) == 200.0
    assert calculate_heat_recovery_rate_pct(500.0, 1000.0) == 50.0

    with pytest.raises(ValueError):
        calculate_pue(900.0, 1000.0)

    with pytest.raises(ValueError):
        calculate_wue(-10.0, 1000.0)


def test_ripplemind_deterministic_simulation():
    snapshot = {
        "it_load_kwh_24h": 50000.0,
        "total_facility_kwh_24h": 65000.0,
        "water_consumed_liters_24h": 40000.0,
        "renewable_share_pct": 60.0,
        "grid_carbon_intensity_gco2_kwh": 300.0,
        "heat_recovered_kwh_th": 15000.0,
        "deferrable_load_kw": 12.0,
    }
    proj = simulate_ripplemind_impact(snapshot, ["energy", "water", "thermal", "community"])
    assert proj["data_label"] == "SIMULATED"
    assert proj["calculation_mode"] == "deterministic_python"
    assert proj["first_order_direct"]["projected_pue"] < proj["first_order_direct"]["baseline_pue"]
    assert proj["first_order_direct"]["water_saved_liters_24h"] > 0
    assert proj["third_order_community_annualized"]["annual_carbon_saved_tonnes"] > 0


def test_dashboard_and_datacenter_endpoints():
    seed_simulated_datacenter()
    app.dependency_overrides[get_current_user] = lambda: {
        "uid": "test-uid-m1",
        "email": "operator@econexus.local",
        "name": "Operator",
    }
    client = TestClient(app)
    try:
        dash_resp = client.get("/api/dashboard/summary")
        assert dash_resp.status_code == 200
        dash = dash_resp.json()
        assert dash["data_label"] == "SIMULATED"
        assert dash["is_simulated"] is True
        assert len(dash["facilities"]) == 3
        assert dash["energy"]["avg_pue"] > 1.0
        assert dash["utilization"]["total_servers"] == 11

        fac_resp = client.get("/api/datacenter/facilities")
        assert fac_resp.status_code == 200
        facs = fac_resp.json()["facilities"]
        first_id = facs[0]["id"]

        tel_resp = client.get(f"/api/datacenter/facilities/{first_id}/telemetry?limit=12")
        assert tel_resp.status_code == 200
        tel = tel_resp.json()
        assert tel["data_label"] == "SIMULATED"
        assert len(tel["telemetry"]) == 12
        assert len(tel["servers"]) >= 1
        assert len(tel["workloads"]) >= 1
    finally:
        app.dependency_overrides.clear()
