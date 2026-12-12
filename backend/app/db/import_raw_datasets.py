"""Safe, idempotent SQLite import pipeline for external reference datasets in backend/data/raw/.

Rules enforced:
- Never modifies or deletes original files in backend/data/raw/.
- Keeps external reference tables (ref_*) strictly separated from SIMULATED demo tables.
- Aggregates huge cluster traces (NODE_CPU_UTILIZATION.csv, trace_seren.csv) in streaming mode.
- Never treats CPU utilization as electricity consumption.

Usage:
    python -m app.db.import_raw_datasets
    python -m app.db.import_raw_datasets --force
"""

import argparse
import csv
import math
import sqlite3
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from app.db.sqlite import get_sqlite_connection, init_sqlite_schema

DEFAULT_RAW_DIR = Path(__file__).resolve().parent.parent.parent / "data" / "raw"


def _to_float(val: str | None) -> float | None:
    if val is None:
        return None
    v = val.strip()
    if not v or v.lower() in {"na", "n/a", "null", "none", "nan"}:
        return None
    try:
        return float(v)
    except ValueError:
        return None


def _to_int(val: str | None) -> int | None:
    if val is None:
        return None
    v = val.strip()
    if not v or v.lower() in {"na", "n/a", "null", "none", "nan"}:
        return None
    try:
        return int(float(v))
    except ValueError:
        return None


def _already_imported(conn: sqlite3.Connection, dataset_key: str) -> bool:
    row = conn.execute(
        "SELECT 1 FROM ref_import_manifest WHERE dataset_key = ?",
        (dataset_key,),
    ).fetchone()
    return row is not None


def _record_manifest(
    conn: sqlite3.Connection,
    dataset_key: str,
    source_file: str,
    target_table: str,
    rows_imported: int,
    notes: str,
) -> None:
    conn.execute(
        """
        INSERT OR REPLACE INTO ref_import_manifest
        (dataset_key, source_file, target_table, rows_imported, imported_at, notes)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (
            dataset_key,
            source_file,
            target_table,
            rows_imported,
            datetime.now(timezone.utc).isoformat(),
            notes,
        ),
    )


def import_cooling_telemetry(conn: sqlite3.Connection, raw_dir: Path, force: bool = False) -> int:
    key = "cooling_dcdata"
    rel = "thermal/DCData.csv"
    path = raw_dir / rel
    if not path.exists() or (not force and _already_imported(conn, key)):
        return 0

    conn.execute("DELETE FROM ref_cooling_telemetry")
    batch: list[tuple[Any, ...]] = []
    count = 0
    with path.open("r", encoding="utf-8-sig", errors="replace", newline="") as f:
        for row in csv.DictReader(f):
            batch.append(
                (
                    (row.get("date") or "").strip(),
                    _to_float(row.get("WBT1")),
                    _to_float(row.get("WBT2")),
                    _to_float(row.get("Chilled Water Outlet Average Temperature")),
                    _to_float(row.get("Chilled Water Inlet Average Temperature")),
                    _to_float(row.get("Cooling Water Outlet Average Temperature")),
                    _to_float(row.get("Cooling Water Inlet Average Temperature")),
                    _to_float(row.get("cool_load")),
                )
            )
            count += 1
            if len(batch) >= 2000:
                conn.executemany(
                    """
                    INSERT INTO ref_cooling_telemetry
                    (recorded_at, wbt1_c, wbt2_c, chilled_water_outlet_c, chilled_water_inlet_c,
                     cooling_water_outlet_c, cooling_water_inlet_c, cool_load_raw, data_origin)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'EXTERNAL_REFERENCE')
                    """,
                    batch,
                )
                batch.clear()
    if batch:
        conn.executemany(
            """
            INSERT INTO ref_cooling_telemetry
            (recorded_at, wbt1_c, wbt2_c, chilled_water_outlet_c, chilled_water_inlet_c,
             cooling_water_outlet_c, cooling_water_inlet_c, cool_load_raw, data_origin)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'EXTERNAL_REFERENCE')
            """,
            batch,
        )

    _record_manifest(
        conn,
        key,
        rel,
        "ref_cooling_telemetry",
        count,
        "5-minute measured HVAC cooling telemetry; cool_load unit unlabelled in source.",
    )
    return count


def import_water_wue_scenarios(conn: sqlite3.Connection, raw_dir: Path, force: bool = False) -> int:
    key = "water_wue_africa"
    rel = "water/wue_african_datacenters.csv"
    path = raw_dir / rel
    if not path.exists() or (not force and _already_imported(conn, key)):
        return 0

    conn.execute("DELETE FROM ref_water_wue_scenarios")
    rows: list[tuple[Any, ...]] = []
    with path.open("r", encoding="utf-8-sig", errors="replace", newline="") as f:
        for row in csv.DictReader(f):
            rows.append(
                (
                    (row.get("country") or "").strip(),
                    (row.get("climate_region") or "").strip(),
                    (row.get("scenario") or "").strip(),
                    _to_float(row.get("energy_kwh")),
                    _to_float(row.get("pue_scenario")),
                    _to_float(row.get("wue_onsite_L_per_kWh")),
                    _to_float(row.get("wue_offsite_L_per_kWh")),
                    _to_float(row.get("water_onsite_L")),
                    _to_float(row.get("water_offsite_L")),
                    _to_float(row.get("water_leak_L")),
                    _to_float(row.get("water_total_L")),
                    _to_float(row.get("wet_bulb_C")),
                )
            )

    conn.executemany(
        """
        INSERT INTO ref_water_wue_scenarios
        (country, climate_region, scenario, energy_kwh, pue_scenario,
         wue_onsite_l_per_kwh, wue_offsite_l_per_kwh, water_onsite_l,
         water_offsite_l, water_leak_l, water_total_l, wet_bulb_c, data_origin)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'EXTERNAL_REFERENCE')
        """,
        rows,
    )
    _record_manifest(
        conn,
        key,
        rel,
        "ref_water_wue_scenarios",
        len(rows),
        "Modelled country/climate WUE scenarios (dropped duplicate WUE/leakage columns).",
    )
    return len(rows)


def import_grid_carbon_india(conn: sqlite3.Connection, raw_dir: Path, force: bool = False) -> int:
    key = "carbon_grid_india"
    rel = "carbon/india_monthly_full_release_long_format.csv"
    path = raw_dir / rel
    if not path.exists() or (not force and _already_imported(conn, key)):
        return 0

    conn.execute("DELETE FROM ref_grid_carbon_india")
    allowed_categories = {"Power sector emissions", "Electricity generation"}
    batch: list[tuple[Any, ...]] = []
    count = 0
    with path.open("r", encoding="utf-8-sig", errors="replace", newline="") as f:
        for row in csv.DictReader(f):
            cat = (row.get("Category") or "").strip()
            val = _to_float(row.get("Value"))
            if cat not in allowed_categories or val is None:
                continue
            batch.append(
                (
                    (row.get("Country") or "").strip(),
                    (row.get("State") or "").strip(),
                    (row.get("State type") or "").strip(),
                    (row.get("Date") or "").strip(),
                    cat,
                    (row.get("Subcategory") or "").strip(),
                    (row.get("Variable") or "").strip(),
                    (row.get("Unit") or "").strip(),
                    val,
                )
            )
            count += 1
            if len(batch) >= 5000:
                conn.executemany(
                    """
                    INSERT INTO ref_grid_carbon_india
                    (country, state, state_type, recorded_date, category, subcategory,
                     variable, unit, value, data_origin)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'EXTERNAL_REFERENCE')
                    """,
                    batch,
                )
                batch.clear()
    if batch:
        conn.executemany(
            """
            INSERT INTO ref_grid_carbon_india
            (country, state, state_type, recorded_date, category, subcategory,
             variable, unit, value, data_origin)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'EXTERNAL_REFERENCE')
            """,
            batch,
        )

    _record_manifest(
        conn,
        key,
        rel,
        "ref_grid_carbon_india",
        count,
        "Filtered to non-null Power sector emissions & Electricity generation rows.",
    )
    return count


def import_llm_inference_energy(conn: sqlite3.Connection, raw_dir: Path, force: bool = False) -> int:
    key = "ai_inference_llama3"
    rel = "ai_inference/alpaca_llama3_8b_laptop2.csv"
    path = raw_dir / rel
    if not path.exists() or (not force and _already_imported(conn, key)):
        return 0

    conn.execute("DELETE FROM ref_llm_inference_energy")
    batch: list[tuple[Any, ...]] = []
    count = 0
    with path.open("r", encoding="utf-8-sig", errors="replace", newline="") as f:
        for row in csv.DictReader(f):
            batch.append(
                (
                    (row.get("model_name") or "").strip(),
                    (row.get("created_at") or "").strip(),
                    _to_int(row.get("total_duration")),
                    _to_int(row.get("prompt_token_length")),
                    _to_int(row.get("response_token_length")),
                    _to_float(row.get("energy_consumption_llm_cpu")),
                    _to_float(row.get("energy_consumption_llm_gpu")),
                    _to_float(row.get("energy_consumption_llm_total")),
                )
            )
            count += 1
            if len(batch) >= 2000:
                conn.executemany(
                    """
                    INSERT INTO ref_llm_inference_energy
                    (model_name, created_at, total_duration_ns, prompt_tokens, response_tokens,
                     energy_cpu_raw, energy_gpu_raw, energy_total_raw, data_origin)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'EXTERNAL_REFERENCE')
                    """,
                    batch,
                )
                batch.clear()
    if batch:
        conn.executemany(
            """
            INSERT INTO ref_llm_inference_energy
            (model_name, created_at, total_duration_ns, prompt_tokens, response_tokens,
             energy_cpu_raw, energy_gpu_raw, energy_total_raw, data_origin)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'EXTERNAL_REFERENCE')
            """,
            batch,
        )

    _record_manifest(
        conn,
        key,
        rel,
        "ref_llm_inference_energy",
        count,
        "Core timing, token, and CPU/GPU energy columns from laptop2 Llama 3 8B benchmark.",
    )
    return count


def import_cluster_cpu_hourly(conn: sqlite3.Connection, raw_dir: Path, force: bool = False) -> int:
    key = "cluster_cpu_hourly"
    rel = "energy/NODE_CPU_UTILIZATION.csv"
    path = raw_dir / rel
    if not path.exists() or (not force and _already_imported(conn, key)):
        return 0

    conn.execute("DELETE FROM ref_cluster_cpu_hourly")
    hourly_vals: dict[str, list[float]] = defaultdict(list)
    hourly_idle_sum: dict[str, int] = defaultdict(int)
    hourly_row_count: dict[str, int] = defaultdict(int)
    hourly_node_count_sum: dict[str, int] = defaultdict(int)

    with path.open("r", encoding="utf-8-sig", errors="replace", newline="") as f:
        reader = csv.reader(f)
        headers = next(reader, None)
        if not headers:
            return 0

        for row in reader:
            if not row:
                continue
            ts = row[0].strip()
            if len(ts) < 13:
                continue
            hour_key = ts[:13] + ":00:00"
            row_vals: list[float] = []
            idle = 0
            for cell in row[1:]:
                if cell:
                    try:
                        v = float(cell)
                        row_vals.append(v)
                        if v < 5.0:
                            idle += 1
                    except ValueError:
                        pass
            if row_vals:
                hourly_vals[hour_key].extend(row_vals)
                hourly_idle_sum[hour_key] += idle
                hourly_node_count_sum[hour_key] += len(row_vals)
                hourly_row_count[hour_key] += 1

    aggregated: list[tuple[Any, ...]] = []
    for hour_key in sorted(hourly_vals.keys()):
        vals = sorted(hourly_vals[hour_key])
        n = len(vals)
        avg_cpu = round(sum(vals) / n, 2)
        p95_idx = min(int(math.ceil(0.95 * n)) - 1, n - 1)
        p95_cpu = round(vals[p95_idx], 2)
        samples = max(hourly_row_count[hour_key], 1)
        avg_nodes = round(hourly_node_count_sum[hour_key] / samples)
        avg_idle = round(hourly_idle_sum[hour_key] / samples)
        aggregated.append((hour_key, avg_nodes, avg_cpu, p95_cpu, avg_idle))

    conn.executemany(
        """
        INSERT INTO ref_cluster_cpu_hourly
        (hour_timestamp, node_count_reporting, avg_cpu_pct, p95_cpu_pct,
         idle_nodes_under_5pct, data_origin)
        VALUES (?, ?, ?, ?, ?, 'EXTERNAL_REFERENCE')
        """,
        aggregated,
    )
    _record_manifest(
        conn,
        key,
        rel,
        "ref_cluster_cpu_hourly",
        len(aggregated),
        "Hourly aggregated CPU % across 248 nodes (CPU utilization only, not electricity).",
    )
    return len(aggregated)


def import_cluster_jobs_daily(conn: sqlite3.Connection, raw_dir: Path, force: bool = False) -> int:
    key = "cluster_jobs_daily"
    rel = "energy/trace_seren.csv"
    path = raw_dir / rel
    if not path.exists() or (not force and _already_imported(conn, key)):
        return 0

    conn.execute("DELETE FROM ref_cluster_jobs_daily")
    buckets: dict[tuple[str, str, str], list[float]] = {}

    with path.open("r", encoding="utf-8-sig", errors="replace", newline="") as f:
        for row in csv.DictReader(f):
            submit_ts = (row.get("submit_time") or "").strip()
            if len(submit_ts) < 10:
                continue
            day_key = submit_ts[:10]
            j_type = (row.get("type") or "Other").strip()
            j_state = (row.get("state") or "UNKNOWN").strip()
            dur = _to_int(row.get("duration")) or 0
            gpu_t = _to_float(row.get("gpu_time")) or 0.0
            q_sec = _to_int(row.get("queue")) or 0

            bkey = (day_key, j_type, j_state)
            if bkey not in buckets:
                buckets[bkey] = [0, 0, 0.0, 0]
            buckets[bkey][0] += 1
            buckets[bkey][1] += dur
            buckets[bkey][2] += gpu_t
            buckets[bkey][3] += q_sec

    rows = [
        (
            day_key,
            j_type,
            j_state,
            int(vals[0]),
            int(vals[1]),
            round(vals[2], 2),
            round(vals[3] / max(vals[0], 1), 2),
        )
        for (day_key, j_type, j_state), vals in sorted(buckets.items())
    ]

    conn.executemany(
        """
        INSERT INTO ref_cluster_jobs_daily
        (job_date, job_type, job_state, job_count, total_duration_sec,
         total_gpu_sec, avg_queue_sec, data_origin)
        VALUES (?, ?, ?, ?, ?, ?, ?, 'EXTERNAL_REFERENCE')
        """,
        rows,
    )
    _record_manifest(
        conn,
        key,
        rel,
        "ref_cluster_jobs_daily",
        len(rows),
        "Daily aggregated job counts, duration, GPU-seconds, and queue wait from trace_seren.csv.",
    )
    return len(rows)


def import_all_reference_datasets(
    raw_dir: Path = DEFAULT_RAW_DIR,
    force: bool = False,
) -> dict[str, int]:
    """Run all 6 external reference dataset importers into SQLite."""
    init_sqlite_schema()
    conn = get_sqlite_connection()
    try:
        results = {
            "ref_cooling_telemetry": import_cooling_telemetry(conn, raw_dir, force=force),
            "ref_water_wue_scenarios": import_water_wue_scenarios(conn, raw_dir, force=force),
            "ref_grid_carbon_india": import_grid_carbon_india(conn, raw_dir, force=force),
            "ref_llm_inference_energy": import_llm_inference_energy(conn, raw_dir, force=force),
            "ref_cluster_cpu_hourly": import_cluster_cpu_hourly(conn, raw_dir, force=force),
            "ref_cluster_jobs_daily": import_cluster_jobs_daily(conn, raw_dir, force=force),
        }
        conn.commit()
        return results
    finally:
        conn.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Import raw reference datasets into SQLite.")
    parser.add_argument("--force", action="store_true", help="Re-import even if already present.")
    args = parser.parse_args()
    counts = import_all_reference_datasets(force=args.force)
    for table, n in counts.items():
        print(f"{table}: {n:,} rows imported")
