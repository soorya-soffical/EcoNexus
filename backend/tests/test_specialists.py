import json
from unittest.mock import AsyncMock, patch

import pytest

from app.agents.specialists import build_domain_facts, run_specialist_agent
from app.db.operational_context import build_operational_baseline
from app.db.seed import seed_simulated_datacenter


def test_build_domain_facts_all_six_domains():
    seed_simulated_datacenter()
    baseline = build_operational_baseline("test-specialists-1").to_agent_dict()

    compute = build_domain_facts("compute", baseline)
    assert any(s["hostname"] == "sn-cpu-02.sim" for s in compute["underutilized_servers"])
    assert len(compute["deferrable_workloads"]) >= 1

    energy = build_domain_facts("energy", baseline)
    assert energy["electricity_power_kw"] < energy["electricity_energy_kwh"]
    assert energy["pue"] > 1.0

    water = build_domain_facts("water", baseline)
    assert water["wue_l_per_kwh"] > 0
    assert "thermal_feasibility_note" in water

    thermal = build_domain_facts("thermal", baseline)
    assert thermal["waste_heat_generated_kw"] >= thermal["technically_recoverable_heat_kw"]
    assert thermal["technically_recoverable_heat_kw"] >= thermal["waste_heat_actually_recovered_kw"]

    carbon = build_domain_facts("carbon", baseline)
    assert carbon["cue_kg_co2e_per_kwh"] > 0
    assert "Scope 2" in carbon["emissions_boundary"]

    community = build_domain_facts("community", baseline)
    assert community["community_heat_demand_available"] is False
    assert "not available" in community["missing_data_limitation"]


@pytest.mark.anyio
async def test_specialist_agent_validates_citations_and_returns_structured_json():
    seed_simulated_datacenter()
    baseline = build_operational_baseline("test-specialists-2").to_agent_dict()
    chunks = [
        {
            "chunk_id": "doc1_p2_c0",
            "doc_name": "heatreuse.pdf",
            "page_number": 2,
            "score": 0.91,
            "text": "Liquid cooling enables 45C heat recovery.",
        }
    ]

    fake_llm_json = json.dumps(
        {
            "analysis": "SIMULATED thermal loop recovers partial waste heat.",
            "recommendations": ["Expand direct-to-chip heat capture."],
            "cited_chunk_ids": ["doc1_p2_c0", "invented_chunk_99"],
            "constraints": ["Keep intake below 27C"],
            "dependencies": ["energy", "community"],
            "potential_conflicts": ["Higher pump power vs heat recovery"],
            "limitations": [],
        }
    )

    with patch("app.agents.specialists.generate_chat_completion", side_effect=AsyncMock(return_value=fake_llm_json)):
        out = await run_specialist_agent(
            domain="thermal",
            prompt="How can we recover more waste heat?",
            snapshot=baseline,
            retrieved_chunks=chunks,
            intent="Increase heat recovery",
        )

    assert out["agent_id"] == "thermal_specialist"
    assert len(out["evidence"]) == 1
    assert out["evidence"][0]["chunk_id"] == "doc1_p2_c0"
    assert len(out["rejected_citations"]) == 1
    assert out["evidence_quality"] == "grounded"
