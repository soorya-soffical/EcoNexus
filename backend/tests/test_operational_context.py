import pytest
from pydantic import ValidationError

from app.calculations.metrics import (
    calculate_cue,
    daily_to_annual,
    gallons_to_litres,
    kw_to_kwh,
    kwh_to_kw,
    litres_to_m3,
)
from app.db.operational_context import build_operational_baseline
from app.db.seed import seed_simulated_datacenter


def test_unit_conversions_and_cue():
    assert kw_to_kwh(100.0, 24.0) == 2400.0
    assert kwh_to_kw(2400.0, 24.0) == 100.0
    assert round(gallons_to_litres(10.0), 2) == 37.85
    assert litres_to_m3(2500.0) == 2.5
    assert daily_to_annual(10.0) == 3650.0
    assert calculate_cue(500.0, 1000.0) == 0.5


def test_operational_baseline_is_immutable_and_consistent():
    seed_simulated_datacenter()
    baseline = build_operational_baseline(analysis_id="test-run-1")

    assert baseline.analysis_id == "test-run-1"
    assert baseline.reporting_period == "24h"
    assert baseline.reporting_period_hours == 24.0
    assert baseline.electricity_power_kw < baseline.electricity_energy_kwh
    assert baseline.water_flow_litres_per_hour < baseline.water_volume_litres
    assert baseline.server_count == 11
    assert len(baseline.servers) == 11
    assert len(baseline.workloads) == 8
    assert baseline.data_source == "SQLite:SIMULATED"
    assert baseline.cue_kg_co2e_per_kwh > 0
    assert len(baseline.source_record_ids["telemetry_snapshot_ids"]) == 72

    # Immutability check: agents cannot mutate the central baseline
    with pytest.raises(ValidationError):
        baseline.pue = 1.0  # type: ignore[misc]
