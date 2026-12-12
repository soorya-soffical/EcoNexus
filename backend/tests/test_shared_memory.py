from app.agents.shared_memory import SharedAgentMemory


def test_shared_memory_publish_read_and_baseline_protection():
    baseline = {
        "analysis_id": "run-mem-1",
        "data_source": "SQLite:SIMULATED",
        "pue": 1.28,
        "wue_l_per_kwh": 0.65,
        "cue_kg_co2e_per_kwh": 0.19,
        "carbon_emissions_kg_co2e": 1200.0,
        "heat_recovery_rate_pct": 35.0,
        "deferrable_load_kw": 12.0,
    }
    mem = SharedAgentMemory(analysis_id="run-mem-1", baseline_snapshot=baseline)

    # Attempting to mutate returned baseline copy must not alter internal baseline
    copy = mem.get_baseline_copy()
    copy["pue"] = 999.0
    assert mem.get_baseline_copy()["pue"] == 1.28

    mem.publish(
        {
            "agent_id": "energy_specialist",
            "domain": "energy",
            "analysis": "Chiller overhead raises PUE to 1.28.",
            "deterministic_metrics": {"pue": 1.28},
            "recommendations": ["Evaluate evaporative economizer."],
            "evidence": [],
            "constraints": ["Keep intake below 27C"],
            "dependencies": ["water", "thermal"],
            "potential_conflicts": ["Water vs Energy"],
        }
    )

    # Water specialist reads Energy's finding
    water_inbox = mem.read_for_agent("water")
    assert "energy" in water_inbox
    assert "Chiller overhead" in water_inbox["energy"]["findings"]

    finalized = mem.finalize_for_negotiation()
    log = finalized["communication_log"]
    assert len(log) == 2  # energy -> water, energy -> negotiation_engine
    assert log[0]["from_agent"] == "energy_specialist"
    assert log[0]["to_agent"] == "water_specialist"
    assert log[1]["to_agent"] == "negotiation_engine"
