from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query

from app.auth.firebase import get_current_user
from app.db.sqlite import get_sqlite_connection

router = APIRouter(prefix="/api/dashboard", tags=["dashboard"])


@router.get("/summary")
def dashboard_summary(
    facility_id: int | None = Query(default=None, description="Optional facility filter"),
    current_user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    """Return aggregated SIMULATED operational KPIs, KB stats, and recent analyses."""
    conn = get_sqlite_connection()
    try:
        facilities = [
            dict(row)
            for row in conn.execute(
                "SELECT id, code, name, region, climate_zone, cooling_type, total_capacity_kw, is_simulated, data_label FROM facilities ORDER BY id"
            ).fetchall()
        ]

        if facility_id is not None and not any(f["id"] == facility_id for f in facilities):
            raise HTTPException(status_code=404, detail="Facility not found")

        where_clause = "WHERE facility_id = ?" if facility_id is not None else ""
        params = (facility_id,) if facility_id is not None else ()

        # Latest snapshot per facility (or filtered facility) for current KPIs
        latest_sql = f"""
            SELECT t.*
            FROM telemetry_snapshots t
            INNER JOIN (
                SELECT facility_id, MAX(recorded_at) AS max_ts
                FROM telemetry_snapshots
                {where_clause}
                GROUP BY facility_id
            ) latest
            ON t.facility_id = latest.facility_id AND t.recorded_at = latest.max_ts
        """
        latest_rows = [dict(r) for r in conn.execute(latest_sql, params).fetchall()]

        if not latest_rows:
            energy = {"total_kwh_24h": 0.0, "it_load_kwh": 0.0, "avg_pue": 0.0, "avg_renewable_pct": 0.0}
            water = {"consumed_liters_24h": 0.0, "withdrawal_liters_24h": 0.0, "avg_wue": 0.0}
            carbon = {"scope2_kg_24h": 0.0, "avg_grid_intensity_gco2_kwh": 0.0}
        else:
            agg_sql = f"""
                SELECT
                    ROUND(SUM(total_facility_kwh), 1) AS total_kwh_24h,
                    ROUND(SUM(it_load_kwh), 1) AS it_load_kwh_24h,
                    ROUND(AVG(pue), 3) AS avg_pue,
                    ROUND(AVG(renewable_share_pct), 1) AS avg_renewable_pct,
                    ROUND(SUM(water_consumed_liters), 1) AS consumed_liters_24h,
                    ROUND(SUM(water_withdrawal_liters), 1) AS withdrawal_liters_24h,
                    ROUND(AVG(wue_l_per_kwh), 3) AS avg_wue,
                    ROUND(SUM(scope2_emissions_kgco2), 1) AS scope2_kg_24h,
                    ROUND(AVG(grid_carbon_intensity_gco2_kwh), 1) AS avg_grid_intensity_gco2_kwh,
                    ROUND(SUM(heat_recovered_kwh_th), 1) AS heat_recovered_kwh_24h
                FROM telemetry_snapshots
                {where_clause}
            """
            agg = dict(conn.execute(agg_sql, params).fetchone())
            energy = {
                "total_kwh_24h": agg["total_kwh_24h"] or 0.0,
                "it_load_kwh_24h": agg["it_load_kwh_24h"] or 0.0,
                "avg_pue": agg["avg_pue"] or 0.0,
                "avg_renewable_pct": agg["avg_renewable_pct"] or 0.0,
                "heat_recovered_kwh_24h": agg["heat_recovered_kwh_24h"] or 0.0,
            }
            water = {
                "consumed_liters_24h": agg["consumed_liters_24h"] or 0.0,
                "withdrawal_liters_24h": agg["withdrawal_liters_24h"] or 0.0,
                "avg_wue": agg["avg_wue"] or 0.0,
            }
            carbon = {
                "scope2_kg_24h": agg["scope2_kg_24h"] or 0.0,
                "avg_grid_intensity_gco2_kwh": agg["avg_grid_intensity_gco2_kwh"] or 0.0,
            }

        srv_sql = f"""
            SELECT
                COUNT(*) AS total_servers,
                SUM(CASE WHEN status = 'active' THEN 1 ELSE 0 END) AS active_servers,
                ROUND(AVG(cpu_utilization_pct), 1) AS avg_cpu_pct,
                ROUND(AVG(CASE WHEN hardware_tier = 'GPU_CLUSTER' THEN gpu_utilization_pct END), 1) AS avg_gpu_pct
            FROM servers
            {where_clause}
        """
        srv = dict(conn.execute(srv_sql, params).fetchone())
        utilization = {
            "total_servers": srv["total_servers"] or 0,
            "active_servers": srv["active_servers"] or 0,
            "avg_cpu_pct": srv["avg_cpu_pct"] or 0.0,
            "avg_gpu_pct": srv["avg_gpu_pct"] or 0.0,
        }

        kb = dict(
            conn.execute(
                """
                SELECT
                    COUNT(*) AS document_count,
                    COALESCE(SUM(chunk_count), 0) AS total_chunks,
                    COALESCE(SUM(page_count), 0) AS total_pages
                FROM indexed_documents
                WHERE status = 'indexed'
                """
            ).fetchone()
        )

        recent_analyses = [
            dict(r)
            for r in conn.execute(
                """
                SELECT id, prompt, intent, status, created_at, completed_at
                FROM analysis_runs
                ORDER BY created_at DESC
                LIMIT 5
                """
            ).fetchall()
        ]

        return {
            "data_label": "SIMULATED",
            "is_simulated": True,
            "user": current_user,
            "selected_facility_id": facility_id,
            "facilities": facilities,
            "energy": energy,
            "water": water,
            "carbon": carbon,
            "utilization": utilization,
            "kb_stats": kb,
            "recent_analyses": recent_analyses,
        }
    finally:
        conn.close()
