import sqlite3
from pathlib import Path

from app.config import settings


SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS facilities (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    code TEXT UNIQUE NOT NULL,
    name TEXT NOT NULL,
    region TEXT NOT NULL,
    climate_zone TEXT NOT NULL,
    cooling_type TEXT NOT NULL,
    total_capacity_kw REAL NOT NULL,
    is_simulated INTEGER NOT NULL DEFAULT 1,
    data_label TEXT NOT NULL DEFAULT 'SIMULATED',
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS servers (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    facility_id INTEGER NOT NULL,
    rack_id TEXT NOT NULL,
    hostname TEXT UNIQUE NOT NULL,
    hardware_tier TEXT NOT NULL,
    rated_power_w REAL NOT NULL,
    cpu_utilization_pct REAL NOT NULL,
    gpu_utilization_pct REAL NOT NULL,
    memory_utilization_pct REAL NOT NULL,
    status TEXT NOT NULL,
    is_simulated INTEGER NOT NULL DEFAULT 1,
    data_label TEXT NOT NULL DEFAULT 'SIMULATED',
    FOREIGN KEY (facility_id) REFERENCES facilities(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS workloads (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    server_id INTEGER NOT NULL,
    workload_name TEXT NOT NULL,
    workload_type TEXT NOT NULL,
    priority TEXT NOT NULL,
    is_deferrable INTEGER NOT NULL DEFAULT 0,
    power_draw_kw REAL NOT NULL,
    duration_hours REAL NOT NULL,
    is_simulated INTEGER NOT NULL DEFAULT 1,
    data_label TEXT NOT NULL DEFAULT 'SIMULATED',
    FOREIGN KEY (server_id) REFERENCES servers(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS telemetry_snapshots (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    facility_id INTEGER NOT NULL,
    recorded_at TEXT NOT NULL,
    it_load_kwh REAL NOT NULL,
    total_facility_kwh REAL NOT NULL,
    pue REAL NOT NULL,
    renewable_share_pct REAL NOT NULL,
    grid_carbon_intensity_gco2_kwh REAL NOT NULL,
    scope2_emissions_kgco2 REAL NOT NULL,
    water_withdrawal_liters REAL NOT NULL,
    water_consumed_liters REAL NOT NULL,
    wue_l_per_kwh REAL NOT NULL,
    intake_temp_c REAL NOT NULL,
    exhaust_temp_c REAL NOT NULL,
    cooling_cop REAL NOT NULL,
    heat_recovered_kwh_th REAL NOT NULL,
    community_heat_exported_kwh_th REAL NOT NULL,
    is_simulated INTEGER NOT NULL DEFAULT 1,
    data_label TEXT NOT NULL DEFAULT 'SIMULATED',
    FOREIGN KEY (facility_id) REFERENCES facilities(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS indexed_documents (
    id TEXT PRIMARY KEY,
    filename TEXT NOT NULL,
    file_hash TEXT NOT NULL,
    page_count INTEGER NOT NULL,
    chunk_count INTEGER NOT NULL,
    uploaded_by_uid TEXT NOT NULL,
    uploaded_at TEXT NOT NULL,
    status TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS analysis_runs (
    id TEXT PRIMARY KEY,
    user_uid TEXT NOT NULL,
    prompt TEXT NOT NULL,
    intent TEXT,
    domains_json TEXT,
    status TEXT NOT NULL,
    final_answer TEXT,
    negotiation_summary_json TEXT,
    ripplemind_projection_json TEXT,
    citations_json TEXT,
    steps_json TEXT,
    created_at TEXT NOT NULL,
    completed_at TEXT
);

CREATE TABLE IF NOT EXISTS ref_import_manifest (
    dataset_key TEXT PRIMARY KEY,
    source_file TEXT NOT NULL,
    target_table TEXT NOT NULL,
    rows_imported INTEGER NOT NULL,
    imported_at TEXT NOT NULL,
    notes TEXT
);

CREATE TABLE IF NOT EXISTS ref_cooling_telemetry (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    recorded_at TEXT NOT NULL,
    wbt1_c REAL,
    wbt2_c REAL,
    chilled_water_outlet_c REAL,
    chilled_water_inlet_c REAL,
    cooling_water_outlet_c REAL,
    cooling_water_inlet_c REAL,
    cool_load_raw REAL,
    data_origin TEXT NOT NULL DEFAULT 'EXTERNAL_REFERENCE'
);

CREATE TABLE IF NOT EXISTS ref_water_wue_scenarios (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    country TEXT NOT NULL,
    climate_region TEXT NOT NULL,
    scenario TEXT NOT NULL,
    energy_kwh REAL,
    pue_scenario REAL,
    wue_onsite_l_per_kwh REAL,
    wue_offsite_l_per_kwh REAL,
    water_onsite_l REAL,
    water_offsite_l REAL,
    water_leak_l REAL,
    water_total_l REAL,
    wet_bulb_c REAL,
    data_origin TEXT NOT NULL DEFAULT 'EXTERNAL_REFERENCE'
);

CREATE TABLE IF NOT EXISTS ref_grid_carbon_india (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    country TEXT NOT NULL,
    state TEXT NOT NULL,
    state_type TEXT NOT NULL,
    recorded_date TEXT NOT NULL,
    category TEXT NOT NULL,
    subcategory TEXT NOT NULL,
    variable TEXT NOT NULL,
    unit TEXT NOT NULL,
    value REAL NOT NULL,
    data_origin TEXT NOT NULL DEFAULT 'EXTERNAL_REFERENCE'
);
CREATE INDEX IF NOT EXISTS idx_ref_grid_carbon_state_date
    ON ref_grid_carbon_india (state, recorded_date, variable);

CREATE TABLE IF NOT EXISTS ref_llm_inference_energy (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    model_name TEXT NOT NULL,
    created_at TEXT NOT NULL,
    total_duration_ns INTEGER,
    prompt_tokens INTEGER,
    response_tokens INTEGER,
    energy_cpu_raw REAL,
    energy_gpu_raw REAL,
    energy_total_raw REAL,
    data_origin TEXT NOT NULL DEFAULT 'EXTERNAL_REFERENCE'
);

CREATE TABLE IF NOT EXISTS ref_cluster_cpu_hourly (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    hour_timestamp TEXT UNIQUE NOT NULL,
    node_count_reporting INTEGER NOT NULL,
    avg_cpu_pct REAL NOT NULL,
    p95_cpu_pct REAL NOT NULL,
    idle_nodes_under_5pct INTEGER NOT NULL,
    data_origin TEXT NOT NULL DEFAULT 'EXTERNAL_REFERENCE'
);

CREATE TABLE IF NOT EXISTS ref_cluster_jobs_daily (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    job_date TEXT NOT NULL,
    job_type TEXT NOT NULL,
    job_state TEXT NOT NULL,
    job_count INTEGER NOT NULL,
    total_duration_sec INTEGER NOT NULL,
    total_gpu_sec REAL NOT NULL,
    avg_queue_sec REAL NOT NULL,
    data_origin TEXT NOT NULL DEFAULT 'EXTERNAL_REFERENCE'
);
CREATE INDEX IF NOT EXISTS idx_ref_jobs_date
    ON ref_cluster_jobs_daily (job_date, job_type);
"""


def get_sqlite_connection() -> sqlite3.Connection:
    """Open a SQLite connection, ensuring the parent data directory exists."""
    db_path = Path(settings.sqlite_path)
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


def init_sqlite_schema() -> None:
    """Create all SQLite tables if they do not already exist."""
    conn = get_sqlite_connection()
    try:
        conn.executescript(SCHEMA_SQL)
        conn.commit()
    finally:
        conn.close()


def check_sqlite_health() -> dict[str, str]:
    """Verify SQLite is reachable and responsive."""
    try:
        conn = get_sqlite_connection()
        conn.execute("SELECT 1").fetchone()
        conn.close()
        return {"status": "ok", "path": settings.sqlite_path}
    except Exception as exc:
        return {"status": "error", "error": str(exc)}
