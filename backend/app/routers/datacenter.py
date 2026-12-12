from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query

from app.auth.firebase import get_current_user
from app.db.sqlite import get_sqlite_connection

router = APIRouter(prefix="/api/datacenter", tags=["datacenter"])


@router.get("/facilities")
def list_facilities(
    _: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    """List all SIMULATED data center facilities."""
    conn = get_sqlite_connection()
    try:
        rows = conn.execute(
            """
            SELECT id, code, name, region, climate_zone, cooling_type,
                   total_capacity_kw, is_simulated, data_label, created_at
            FROM facilities
            ORDER BY id
            """
        ).fetchall()
        return {
            "data_label": "SIMULATED",
            "is_simulated": True,
            "facilities": [dict(r) for r in rows],
        }
    finally:
        conn.close()


@router.get("/facilities/{facility_id}/telemetry")
def get_facility_telemetry(
    facility_id: int,
    limit: int = Query(default=24, ge=1, le=168),
    _: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    """Return SIMULATED facility telemetry snapshots, servers, and workloads."""
    conn = get_sqlite_connection()
    try:
        facility_row = conn.execute(
            "SELECT * FROM facilities WHERE id = ?",
            (facility_id,),
        ).fetchone()
        if not facility_row:
            raise HTTPException(status_code=404, detail="Facility not found")

        telemetry_rows = conn.execute(
            """
            SELECT *
            FROM telemetry_snapshots
            WHERE facility_id = ?
            ORDER BY recorded_at DESC
            LIMIT ?
            """,
            (facility_id, limit),
        ).fetchall()

        server_rows = conn.execute(
            """
            SELECT *
            FROM servers
            WHERE facility_id = ?
            ORDER BY rack_id, hostname
            """,
            (facility_id,),
        ).fetchall()

        workload_rows = conn.execute(
            """
            SELECT w.*, s.hostname, s.rack_id
            FROM workloads w
            INNER JOIN servers s ON w.server_id = s.id
            WHERE s.facility_id = ?
            ORDER BY w.priority, w.workload_name
            """,
            (facility_id,),
        ).fetchall()

        return {
            "data_label": "SIMULATED",
            "is_simulated": True,
            "facility": dict(facility_row),
            "telemetry": [dict(r) for r in telemetry_rows],
            "servers": [dict(r) for r in server_rows],
            "workloads": [dict(r) for r in workload_rows],
        }
    finally:
        conn.close()


@router.get("/references")
def list_external_references(
    _: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    """Return manifest and summary stats of imported EXTERNAL_REFERENCE datasets."""
    conn = get_sqlite_connection()
    try:
        manifest = [
            dict(r)
            for r in conn.execute(
                "SELECT * FROM ref_import_manifest ORDER BY target_table"
            ).fetchall()
        ]
        return {
            "data_origin": "EXTERNAL_REFERENCE",
            "manifest": manifest,
        }
    finally:
        conn.close()
