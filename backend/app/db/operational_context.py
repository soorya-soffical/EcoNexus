"""Central Operational Data Context Layer.

Reads SQLite operational telemetry once per analysis run, normalizes units,
checks for missing/duplicate/conflicting records, preserves source record IDs
and timestamps, and produces one immutable OperationalBaseline shared by all agents.
"""

from datetime import datetime, timezone
from typing import Any

from pydantic import BaseModel, ConfigDict

from app.calculations.metrics import (
    calculate_cue,
    calculate_heat_recovery_rate_pct,
    calculate_pue,
    calculate_scope2_emissions_kg,
    calculate_wue,
    daily_to_annual,
    kg_day_to_tonnes_year,
    kwh_day_to_mwh_year,
    kwh_to_kw,
    litres_to_m3,
)
from app.db.sqlite import get_sqlite_connection


class ServerRecord(BaseModel):
    model_config = ConfigDict(frozen=True)

    id: int
    facility_id: int
    rack_id: str
    hostname: str
    hardware_tier: str
    rated_power_w: float
    cpu_utilization_pct: float
    gpu_utilization_pct: float | None
    memory_utilization_pct: float
    status: str


class WorkloadRecord(BaseModel):
    model_config = ConfigDict(frozen=True)

    id: int
    server_id: int
    hostname: str
    workload_name: str
    workload_type: str
    priority: str
    is_deferrable: bool
    power_draw_kw: float
    duration_hours: float


class OperationalBaseline(BaseModel):
    """Immutable single source of truth shared across all 6 specialist agents."""

    model_config = ConfigDict(frozen=True)

    facility_id: int | None
    facility_codes: tuple[str, ...]
    analysis_id: str
    reporting_period: str
    reporting_period_hours: float
    period_start: str
    period_end: str

    # Electricity: power (kW) strictly separated from energy (kWh)
    electricity_power_kw: float
    it_power_kw: float
    electricity_energy_kwh: float
    it_energy_kwh: float
    deferrable_load_kw: float

    # Water: volume (L) and flow rate (L/h)
    water_volume_litres: float
    water_withdrawal_litres: float
    water_flow_litres_per_hour: float

    # Compute & Server inventory
    server_count: int
    active_server_count: int
    server_utilisation: dict[str, float | None]
    servers: tuple[ServerRecord, ...]
    workloads: tuple[WorkloadRecord, ...]

    # Thermal & Waste Heat (kW and kWh_th)
    cooling_temperature_celsius: dict[str, float]
    waste_heat_generated_kw: float
    waste_heat_recovered_kw: float
    waste_heat_exported_kw: float
    waste_heat_generated_kwh_th: float
    waste_heat_recovered_kwh_th: float
    waste_heat_exported_kwh_th: float

    # Carbon & Renewables
    carbon_emissions_kg_co2e: float
    carbon_emissions_period_weighted_kg_co2e: float
    carbon_emissions_tonnes_co2e_year: float
    grid_carbon_intensity: float
    renewable_energy_share: float

    # Standardized Annual Equivalents (365-day scaling)
    electricity_energy_kwh_year: float
    electricity_energy_mwh_year: float
    water_volume_m3_year: float
    waste_heat_generated_mwh_th_year: float
    waste_heat_recovered_mwh_th_year: float

    # Efficiency Ratios
    pue: float
    wue_l_per_kwh: float
    cue_kg_co2e_per_kwh: float
    heat_recovery_rate_pct: float

    # Provenance & Validation
    data_source: str
    measurement_timestamp: str
    source_record_ids: dict[str, tuple[int, ...]]
    discrepancies: tuple[str, ...]
    missing_fields: tuple[str, ...]

    def to_agent_dict(self) -> dict[str, Any]:
        """Return a JSON-serializable copy without mutating the frozen baseline."""
        return self.model_dump()


def build_operational_baseline(
    analysis_id: str,
    facility_id: int | None = None,
) -> OperationalBaseline:
    """Read SQLite operational records once and construct an immutable baseline."""
    conn = get_sqlite_connection()
    try:
        fac_where = "WHERE id = ?" if facility_id is not None else ""
        fac_params = (facility_id,) if facility_id is not None else ()
        facilities = conn.execute(
            f"SELECT id, code FROM facilities {fac_where} ORDER BY id",
            fac_params,
        ).fetchall()
        if facility_id is not None and not facilities:
            raise ValueError(f"Facility id={facility_id} not found in SQLite.")

        facility_ids = tuple(int(r["id"]) for r in facilities)
        facility_codes = tuple(str(r["code"]) for r in facilities)

        snap_where = "WHERE facility_id = ?" if facility_id is not None else ""
        snap_params = (facility_id,) if facility_id is not None else ()
        snapshots = conn.execute(
            f"SELECT * FROM telemetry_snapshots {snap_where} ORDER BY recorded_at ASC",
            snap_params,
        ).fetchall()

        if not snapshots:
            raise ValueError("No telemetry_snapshots found in SQLite for baseline.")

        discrepancies: list[str] = []
        missing_fields: list[str] = []

        # Detect duplicate (facility_id, recorded_at) snapshots
        seen_keys: set[tuple[int, str]] = set()
        dup_count = 0
        for s in snapshots:
            key = (int(s["facility_id"]), str(s["recorded_at"]))
            if key in seen_keys:
                dup_count += 1
            seen_keys.add(key)
        if dup_count > 0:
            discrepancies.append(f"Detected {dup_count} duplicate (facility_id, recorded_at) telemetry rows.")

        # Determine reporting period
        timestamps = [str(s["recorded_at"]) for s in snapshots]
        period_start = min(timestamps)
        period_end = max(timestamps)
        unique_hours = len({ts[:13] for ts in timestamps})
        reporting_hours = float(max(unique_hours, 1))
        reporting_period = f"{int(reporting_hours)}h"

        # Sum energy, water, emissions, and heat across the reporting window
        it_energy_kwh = round(sum(float(s["it_load_kwh"]) for s in snapshots), 2)
        total_energy_kwh = round(sum(float(s["total_facility_kwh"]) for s in snapshots), 2)
        water_consumed_l = round(sum(float(s["water_consumed_liters"]) for s in snapshots), 2)
        water_withdrawal_l = round(sum(float(s["water_withdrawal_liters"]) for s in snapshots), 2)
        summed_scope2_kg = round(sum(float(s["scope2_emissions_kgco2"]) for s in snapshots), 2)
        heat_recovered_kwh_th = round(sum(float(s["heat_recovered_kwh_th"]) for s in snapshots), 2)
        heat_exported_kwh_th = round(sum(float(s["community_heat_exported_kwh_th"]) for s in snapshots), 2)

        # Energy-weighted averages for grid carbon intensity & renewable share
        weighted_ci = (
            sum(float(s["grid_carbon_intensity_gco2_kwh"]) * float(s["total_facility_kwh"]) for s in snapshots)
            / max(total_energy_kwh, 1.0)
        )
        weighted_ren = (
            sum(float(s["renewable_share_pct"]) * float(s["total_facility_kwh"]) for s in snapshots)
            / max(total_energy_kwh, 1.0)
        )
        grid_ci = round(weighted_ci, 2)
        renewable_share = round(weighted_ren, 2)

        # Check Scope 2 consistency between summed hourly rows vs weighted formula
        recalc_scope2 = calculate_scope2_emissions_kg(total_energy_kwh, grid_ci, renewable_share)
        if abs(summed_scope2_kg - recalc_scope2) > max(5.0, summed_scope2_kg * 0.02):
            discrepancies.append(
                f"Hourly summed Scope 2 ({summed_scope2_kg} kg CO2e) differs from period-weighted "
                f"calculation ({recalc_scope2} kg CO2e) due to diurnal renewable/carbon covariance."
            )

        # Validate heat exported <= heat recovered <= generated
        if heat_exported_kwh_th > heat_recovered_kwh_th:
            discrepancies.append(
                f"Exported community heat ({heat_exported_kwh_th} kWh_th) exceeds recovered heat ({heat_recovered_kwh_th} kWh_th)."
            )

        # Thermal averages
        n_snaps = len(snapshots)
        intake_avg = round(sum(float(s["intake_temp_c"]) for s in snapshots) / n_snaps, 2)
        exhaust_avg = round(sum(float(s["exhaust_temp_c"]) for s in snapshots) / n_snaps, 2)
        cop_avg = round(sum(float(s["cooling_cop"]) for s in snapshots) / n_snaps, 2)

        # Power (kW) derived strictly from Energy (kWh) / reporting_hours
        electricity_power_kw = kwh_to_kw(total_energy_kwh, reporting_hours)
        it_power_kw = kwh_to_kw(it_energy_kwh, reporting_hours)
        water_flow_l_per_h = round(water_consumed_l / reporting_hours, 2)

        # Approx 100% of IT electrical energy converts to thermal waste heat
        waste_heat_generated_kwh_th = it_energy_kwh
        waste_heat_generated_kw = it_power_kw
        waste_heat_recovered_kw = kwh_to_kw(heat_recovered_kwh_th, reporting_hours)
        waste_heat_exported_kw = kwh_to_kw(heat_exported_kwh_th, reporting_hours)

        # Servers & workloads
        srv_where = "WHERE facility_id = ?" if facility_id is not None else ""
        srv_rows = conn.execute(
            f"SELECT * FROM servers {srv_where} ORDER BY id",
            snap_params,
        ).fetchall()
        servers = tuple(
            ServerRecord(
                id=int(r["id"]),
                facility_id=int(r["facility_id"]),
                rack_id=str(r["rack_id"]),
                hostname=str(r["hostname"]),
                hardware_tier=str(r["hardware_tier"]),
                rated_power_w=float(r["rated_power_w"]),
                cpu_utilization_pct=float(r["cpu_utilization_pct"]),
                gpu_utilization_pct=(
                    float(r["gpu_utilization_pct"])
                    if str(r["hardware_tier"]) == "GPU_CLUSTER"
                    else None
                ),
                memory_utilization_pct=float(r["memory_utilization_pct"]),
                status=str(r["status"]),
            )
            for r in srv_rows
        )

        wl_where = "WHERE s.facility_id = ?" if facility_id is not None else ""
        wl_rows = conn.execute(
            f"""
            SELECT w.*, s.hostname
            FROM workloads w
            INNER JOIN servers s ON w.server_id = s.id
            {wl_where}
            ORDER BY w.id
            """,
            snap_params,
        ).fetchall()
        workloads = tuple(
            WorkloadRecord(
                id=int(r["id"]),
                server_id=int(r["server_id"]),
                hostname=str(r["hostname"]),
                workload_name=str(r["workload_name"]),
                workload_type=str(r["workload_type"]),
                priority=str(r["priority"]),
                is_deferrable=bool(r["is_deferrable"]),
                power_draw_kw=float(r["power_draw_kw"]),
                duration_hours=float(r["duration_hours"]),
            )
            for r in wl_rows
        )

        server_count = len(servers)
        active_server_count = sum(1 for s in servers if s.status == "active")
        avg_cpu = round(sum(s.cpu_utilization_pct for s in servers) / max(server_count, 1), 2)
        gpu_vals = [s.gpu_utilization_pct for s in servers if s.gpu_utilization_pct is not None]
        avg_gpu = round(sum(gpu_vals) / len(gpu_vals), 2) if gpu_vals else None
        avg_mem = round(sum(s.memory_utilization_pct for s in servers) / max(server_count, 1), 2)
        deferrable_kw = round(sum(w.power_draw_kw for w in workloads if w.is_deferrable), 2)

        # Community heat demand & implementation cost are not in SQLite
        missing_fields.append("community_heat_demand_profile")
        missing_fields.append("electricity_water_tariff_costs")

        scale_to_day = 24.0 / reporting_hours
        elec_daily_kwh = total_energy_kwh * scale_to_day
        water_daily_l = water_consumed_l * scale_to_day
        carbon_daily_kg = summed_scope2_kg * scale_to_day
        heat_gen_daily_kwh_th = waste_heat_generated_kwh_th * scale_to_day
        heat_rec_daily_kwh_th = heat_recovered_kwh_th * scale_to_day

        return OperationalBaseline(
            facility_id=facility_id,
            facility_codes=facility_codes,
            analysis_id=analysis_id,
            reporting_period=reporting_period,
            reporting_period_hours=reporting_hours,
            period_start=period_start,
            period_end=period_end,
            electricity_power_kw=electricity_power_kw,
            it_power_kw=it_power_kw,
            electricity_energy_kwh=total_energy_kwh,
            it_energy_kwh=it_energy_kwh,
            deferrable_load_kw=deferrable_kw,
            water_volume_litres=water_consumed_l,
            water_withdrawal_litres=water_withdrawal_l,
            water_flow_litres_per_hour=water_flow_l_per_h,
            server_count=server_count,
            active_server_count=active_server_count,
            server_utilisation={
                "avg_cpu_pct": avg_cpu,
                "avg_gpu_pct": avg_gpu,
                "avg_memory_pct": avg_mem,
            },
            servers=servers,
            workloads=workloads,
            cooling_temperature_celsius={
                "intake_avg_c": intake_avg,
                "exhaust_avg_c": exhaust_avg,
                "delta_t_c": round(exhaust_avg - intake_avg, 2),
                "cooling_cop_avg": cop_avg,
            },
            waste_heat_generated_kw=waste_heat_generated_kw,
            waste_heat_recovered_kw=waste_heat_recovered_kw,
            waste_heat_exported_kw=waste_heat_exported_kw,
            waste_heat_generated_kwh_th=waste_heat_generated_kwh_th,
            waste_heat_recovered_kwh_th=heat_recovered_kwh_th,
            waste_heat_exported_kwh_th=heat_exported_kwh_th,
            carbon_emissions_kg_co2e=summed_scope2_kg,
            carbon_emissions_period_weighted_kg_co2e=recalc_scope2,
            carbon_emissions_tonnes_co2e_year=kg_day_to_tonnes_year(carbon_daily_kg, 365),
            grid_carbon_intensity=grid_ci,
            renewable_energy_share=renewable_share,
            electricity_energy_kwh_year=round(daily_to_annual(elec_daily_kwh, 365), 2),
            electricity_energy_mwh_year=kwh_day_to_mwh_year(elec_daily_kwh, 365),
            water_volume_m3_year=litres_to_m3(daily_to_annual(water_daily_l, 365)),
            waste_heat_generated_mwh_th_year=kwh_day_to_mwh_year(heat_gen_daily_kwh_th, 365),
            waste_heat_recovered_mwh_th_year=kwh_day_to_mwh_year(heat_rec_daily_kwh_th, 365),
            pue=calculate_pue(total_energy_kwh, it_energy_kwh),
            wue_l_per_kwh=calculate_wue(water_consumed_l, it_energy_kwh),
            cue_kg_co2e_per_kwh=calculate_cue(summed_scope2_kg, it_energy_kwh),
            heat_recovery_rate_pct=calculate_heat_recovery_rate_pct(
                heat_recovered_kwh_th, it_energy_kwh
            ),
            data_source="SQLite:SIMULATED",
            measurement_timestamp=datetime.now(timezone.utc).isoformat(),
            source_record_ids={
                "facility_ids": facility_ids,
                "telemetry_snapshot_ids": tuple(int(s["id"]) for s in snapshots),
                "server_ids": tuple(s.id for s in servers),
                "workload_ids": tuple(w.id for w in workloads),
            },
            discrepancies=tuple(discrepancies),
            missing_fields=tuple(missing_fields),
        )
    finally:
        conn.close()
