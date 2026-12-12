from pathlib import Path

from fastapi.testclient import TestClient

from app.auth.firebase import get_current_user
from app.db.import_raw_datasets import import_all_reference_datasets
from app.db.sqlite import get_sqlite_connection
from app.main import app


def test_import_raw_datasets_with_fixtures(tmp_path: Path, monkeypatch):
    from app.config import settings

    monkeypatch.setattr(settings, "sqlite_path", str(tmp_path / "test_ref.db"))
    # Create minimal fixture CSVs matching all 6 raw dataset schemas
    (tmp_path / "thermal").mkdir()
    (tmp_path / "thermal" / "DCData.csv").write_text(
        "date,WBT1,WBT2,Chilled Water Outlet Average Temperature,Chilled Water Inlet Average Temperature,Cooling Water Outlet Average Temperature,Cooling Water Inlet Average Temperature,cool_load\n"
        "2024/10/25 0:00,27.9,26.5,13.4,17.5,28.3,24.6,6400.0\n",
        encoding="utf-8",
    )

    (tmp_path / "water").mkdir()
    (tmp_path / "water" / "wue_african_datacenters.csv").write_text(
        "country,scenario,energy_wh,energy_kwh,wue_onsite,water_onsite_L,leak_fraction,water_leak_L,wue_offsite,pue_scenario,water_offsite_L,water_total_L,wet_bulb_C,wet_bulb_F,wue_onsite_L_per_kWh,share_other_renewables,share_bioenergy,share_solar,share_wind,share_hydro,share_nuclear,share_oil,share_gas,share_coal,wue_offsite_L_per_kWh,leakage_fraction,total_fuel_twh,climate_region\n"
        "Algeria,Llama email,10.0,0.01,1.21,0.012,0.39,0.004,1.40,2.3,0.032,0.049,14.1,57.4,1.21,0,0,0,0,0,0,0.3,0.68,0.002,1.40,0.39,6423001,Mediterranean\n",
        encoding="utf-8",
    )

    (tmp_path / "carbon").mkdir()
    (tmp_path / "carbon" / "india_monthly_full_release_long_format.csv").write_text(
        "Country,Country code,State,State code,State type,Date,Category,Subcategory,Variable,Unit,Value,YoY absolute change,YoY % change\n"
        "India,IND,Karnataka,KA,State,2024-01-01,Power sector emissions,CO2 intensity,CO2 intensity,gCO2/kWh,612.5,,\n"
        "India,IND,Karnataka,KA,State,2024-01-01,Capacity,Aggregate fuel,Clean,MW,,,\n",
        encoding="utf-8",
    )

    (tmp_path / "ai_inference").mkdir()
    (tmp_path / "ai_inference" / "alpaca_llama3_8b_laptop2.csv").write_text(
        ",index,model_name,created_at,total_duration,load_duration,prompt_token_length,prompt_duration,response_token_length,response_duration,prompt,response,energy_consumption_monitoring,energy_consumption_llm_cpu,energy_consumption_llm_gpu,type,clock_duration,start_time,end_time,energy_consumption_llm_total,energy_consumption_llm\n"
        "0,0,llama3,2024-05-26 19:52:20+00:00,12000000000,1000000,18,100,235,200,hi,hello,1e-6,3e-6,0.00016,unknown,0 days 00:00:12,t1,t2,0.000163,0.000163\n",
        encoding="utf-8",
    )

    (tmp_path / "energy").mkdir()
    (tmp_path / "energy" / "NODE_CPU_UTILIZATION.csv").write_text(
        "Time,10.140.1.10,10.140.1.54\n"
        "2023-07-01 08:00:00+08:00,8.1,3.2\n"
        "2023-07-01 08:00:15+08:00,9.5,4.8\n",
        encoding="utf-8",
    )
    (tmp_path / "energy" / "trace_seren.csv").write_text(
        "job_id,user,node_num,gpu_num,cpu_num,type,state,submit_time,start_time,end_time,duration,queue,gpu_time\n"
        "1,u1,1,8,128,Pretrain,COMPLETED,2023-03-01 00:18:22+08:00,2023-03-01 00:18:54+08:00,2023-03-01 00:20:51+08:00,117,32,936.0\n",
        encoding="utf-8",
    )

    counts = import_all_reference_datasets(raw_dir=tmp_path, force=True)
    assert counts["ref_cooling_telemetry"] == 1
    assert counts["ref_water_wue_scenarios"] == 1
    assert counts["ref_grid_carbon_india"] == 1  # Capacity row filtered out
    assert counts["ref_llm_inference_energy"] == 1
    assert counts["ref_cluster_cpu_hourly"] == 1
    assert counts["ref_cluster_jobs_daily"] == 1

    # Verify idempotency when force=False
    second_run = import_all_reference_datasets(raw_dir=tmp_path, force=False)
    assert all(v == 0 for v in second_run.values())

    # Verify API endpoint
    app.dependency_overrides[get_current_user] = lambda: {"uid": "ref-user", "email": "ref@econexus.local"}
    client = TestClient(app)
    try:
        resp = client.get("/api/datacenter/references")
        assert resp.status_code == 200
        body = resp.json()
        assert body["data_origin"] == "EXTERNAL_REFERENCE"
        assert len(body["manifest"]) == 6
    finally:
        app.dependency_overrides.clear()
        conn = get_sqlite_connection()
        conn.execute("DELETE FROM ref_import_manifest")
        conn.commit()
        conn.close()
