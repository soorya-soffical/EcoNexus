"""Deterministic seed script for SIMULATED data center operational records."""

import math
from datetime import datetime, timedelta, timezone

from app.calculations.metrics import (
    calculate_pue,
    calculate_scope2_emissions_kg,
    calculate_wue,
)
from app.db.sqlite import get_sqlite_connection, init_sqlite_schema


def seed_simulated_datacenter(force: bool = False) -> bool:
    """Populate realistic SIMULATED facilities, servers, workloads, and 24h telemetry.

    Returns True if seed data was inserted, False if already populated.
    """
    init_sqlite_schema()
    conn = get_sqlite_connection()
    try:
        existing = conn.execute("SELECT COUNT(*) FROM facilities").fetchone()[0]
        if existing > 0 and not force:
            return False

        if force:
            conn.execute("DELETE FROM telemetry_snapshots")
            conn.execute("DELETE FROM workloads")
            conn.execute("DELETE FROM servers")
            conn.execute("DELETE FROM facilities")

        now = datetime.now(timezone.utc).replace(minute=0, second=0, microsecond=0)
        created_iso = now.isoformat()

        facilities = [
            (
                "DC-NORTH-01",
                "NordicFjord Compute Campus",
                "Northern Europe",
                "Subarctic / Free-Air",
                "Direct-to-Chip Liquid + Heat Recovery",
                4500.0,
                1,
                "SIMULATED",
                created_iso,
            ),
            (
                "DC-WEST-02",
                "Sonora Solar AI Hub",
                "US Southwest",
                "Arid / High Ambient",
                "Closed-Loop Chiller + Hybrid Evaporative",
                6200.0,
                1,
                "SIMULATED",
                created_iso,
            ),
            (
                "DC-EAST-03",
                "MetroGrid Edge Cluster",
                "US East",
                "Temperate Humid",
                "Rear-Door Heat Exchanger + District Loop",
                2800.0,
                1,
                "SIMULATED",
                created_iso,
            ),
        ]

        conn.executemany(
            """
            INSERT INTO facilities
            (code, name, region, climate_zone, cooling_type, total_capacity_kw, is_simulated, data_label, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            facilities,
        )

        facility_rows = conn.execute("SELECT id, code FROM facilities").fetchall()
        facility_ids = {row["code"]: row["id"] for row in facility_rows}

        servers = [
            # DC-NORTH-01
            (facility_ids["DC-NORTH-01"], "RACK-N01", "nf-gpu-01.sim", "GPU_CLUSTER", 6500.0, 74.0, 88.5, 79.0, "active"),
            (facility_ids["DC-NORTH-01"], "RACK-N01", "nf-gpu-02.sim", "GPU_CLUSTER", 6500.0, 68.0, 81.0, 72.5, "active"),
            (facility_ids["DC-NORTH-01"], "RACK-N02", "nf-cpu-01.sim", "CPU_COMPUTE", 1800.0, 52.0, 0.0, 61.0, "active"),
            (facility_ids["DC-NORTH-01"], "RACK-N03", "nf-sto-01.sim", "STORAGE", 1200.0, 31.0, 0.0, 48.0, "active"),
            # DC-WEST-02
            (facility_ids["DC-WEST-02"], "RACK-W01", "sn-gpu-01.sim", "GPU_CLUSTER", 7200.0, 82.0, 93.0, 84.0, "active"),
            (facility_ids["DC-WEST-02"], "RACK-W02", "sn-gpu-02.sim", "GPU_CLUSTER", 7200.0, 79.0, 89.0, 81.0, "active"),
            (facility_ids["DC-WEST-02"], "RACK-W03", "sn-cpu-01.sim", "CPU_COMPUTE", 2100.0, 61.0, 0.0, 66.0, "active"),
            (facility_ids["DC-WEST-02"], "RACK-W04", "sn-cpu-02.sim", "CPU_COMPUTE", 2100.0, 14.0, 0.0, 22.0, "idle"),
            # DC-EAST-03
            (facility_ids["DC-EAST-03"], "RACK-E01", "mg-gpu-01.sim", "GPU_CLUSTER", 5400.0, 65.0, 76.0, 70.0, "active"),
            (facility_ids["DC-EAST-03"], "RACK-E02", "mg-cpu-01.sim", "CPU_COMPUTE", 1600.0, 58.0, 0.0, 64.0, "active"),
            (facility_ids["DC-EAST-03"], "RACK-E03", "mg-sto-01.sim", "STORAGE", 1100.0, 28.0, 0.0, 44.0, "active"),
        ]

        conn.executemany(
            """
            INSERT INTO servers
            (facility_id, rack_id, hostname, hardware_tier, rated_power_w, cpu_utilization_pct, gpu_utilization_pct, memory_utilization_pct, status, is_simulated, data_label)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 1, 'SIMULATED')
            """,
            servers,
        )

        server_rows = conn.execute("SELECT id, hostname FROM servers").fetchall()
        server_ids = {row["hostname"]: row["id"] for row in server_rows}

        workloads = [
            (server_ids["nf-gpu-01.sim"], "ClimateMesh-LLM-Pretrain", "AI_TRAINING", "medium", 1, 5.4, 14.0),
            (server_ids["nf-gpu-02.sim"], "GridForecast-Inference", "INFERENCE", "high", 0, 4.8, 24.0),
            (server_ids["nf-cpu-01.sim"], "Telemetry-Batch-ETL", "BATCH_ETL", "low", 1, 1.1, 6.0),
            (server_ids["sn-gpu-01.sim"], "VisionCore-FineTune", "AI_TRAINING", "medium", 1, 6.3, 10.5),
            (server_ids["sn-gpu-02.sim"], "Realtime-RAG-Serving", "INFERENCE", "high", 0, 5.9, 24.0),
            (server_ids["sn-cpu-01.sim"], "Billing-Ledger-Sync", "WEB_SERVICE", "high", 0, 1.3, 24.0),
            (server_ids["mg-gpu-01.sim"], "Edge-Anomaly-Detect", "INFERENCE", "high", 0, 4.1, 24.0),
            (server_ids["mg-cpu-01.sim"], "Nightly-Archive-Compact", "BATCH_ETL", "low", 1, 0.9, 4.5),
        ]

        conn.executemany(
            """
            INSERT INTO workloads
            (server_id, workload_name, workload_type, priority, is_deferrable, power_draw_kw, duration_hours, is_simulated, data_label)
            VALUES (?, ?, ?, ?, ?, ?, ?, 1, 'SIMULATED')
            """,
            workloads,
        )

        # Generate 24 hourly telemetry snapshots per facility with realistic diurnal variation
        profiles = {
            "DC-NORTH-01": {
                "base_it": 2450.0,
                "overhead_ratio": 1.16,
                "renewable": 92.0,
                "carbon": 48.0,
                "wue_factor": 0.18,
                "intake": 21.5,
                "cop": 5.4,
                "recovery_ratio": 0.62,
                "community_share": 0.85,
            },
            "DC-WEST-02": {
                "base_it": 3850.0,
                "overhead_ratio": 1.34,
                "renewable": 58.0,
                "carbon": 340.0,
                "wue_factor": 1.15,
                "intake": 25.0,
                "cop": 3.8,
                "recovery_ratio": 0.18,
                "community_share": 0.30,
            },
            "DC-EAST-03": {
                "base_it": 1680.0,
                "overhead_ratio": 1.25,
                "renewable": 44.0,
                "carbon": 285.0,
                "wue_factor": 0.64,
                "intake": 23.0,
                "cop": 4.3,
                "recovery_ratio": 0.41,
                "community_share": 0.72,
            },
        }

        snapshots = []
        for code, prof in profiles.items():
            fid = facility_ids[code]
            for h in range(24):
                ts = now - timedelta(hours=(23 - h))
                wave = math.sin((h / 24.0) * 2.0 * math.pi)
                it_load = round(prof["base_it"] * (1.0 + 0.08 * wave), 2)
                total_kwh = round(it_load * (prof["overhead_ratio"] + 0.02 * max(wave, 0)), 2)
                pue = calculate_pue(total_kwh, it_load)
                renewable = round(min(max(prof["renewable"] + 5.0 * wave, 5.0), 99.0), 1)
                carbon = round(max(prof["carbon"] - 25.0 * wave, 20.0), 1)
                scope2 = calculate_scope2_emissions_kg(total_kwh, carbon, renewable)
                water_consumed = round(it_load * (prof["wue_factor"] + 0.05 * max(wave, 0)), 1)
                water_withdrawal = round(water_consumed * 1.22, 1)
                wue = calculate_wue(water_consumed, it_load)
                intake_temp = round(prof["intake"] + 1.2 * wave, 1)
                exhaust_temp = round(intake_temp + 12.4, 1)
                cop = round(prof["cop"] - 0.25 * wave, 2)
                heat_recovered = round(it_load * prof["recovery_ratio"], 2)
                community_heat = round(heat_recovered * prof["community_share"], 2)

                snapshots.append(
                    (
                        fid,
                        ts.isoformat(),
                        it_load,
                        total_kwh,
                        pue,
                        renewable,
                        carbon,
                        scope2,
                        water_withdrawal,
                        water_consumed,
                        wue,
                        intake_temp,
                        exhaust_temp,
                        cop,
                        heat_recovered,
                        community_heat,
                    )
                )

        conn.executemany(
            """
            INSERT INTO telemetry_snapshots
            (
                facility_id, recorded_at, it_load_kwh, total_facility_kwh, pue,
                renewable_share_pct, grid_carbon_intensity_gco2_kwh, scope2_emissions_kgco2,
                water_withdrawal_liters, water_consumed_liters, wue_l_per_kwh,
                intake_temp_c, exhaust_temp_c, cooling_cop,
                heat_recovered_kwh_th, community_heat_exported_kwh_th,
                is_simulated, data_label
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1, 'SIMULATED')
            """,
            snapshots,
        )

        conn.commit()
        return True
    finally:
        conn.close()
