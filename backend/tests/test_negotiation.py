from app.agents.negotiation import detect_and_resolve_conflicts
from app.db.operational_context import build_operational_baseline
from app.db.seed import seed_simulated_datacenter


def test_negotiation_detects_and_resolves_conflicts():
    seed_simulated_datacenter()
    baseline = build_operational_baseline("neg-test-1").to_agent_dict()
    specialist_outputs = {
        "compute": {"deterministic_metrics": {"underutilized_servers": [{"hostname": "sn-cpu-02.sim"}]}, "evidence": []},
        "energy": {"deterministic_metrics": {}, "evidence": []},
        "water": {"deterministic_metrics": {}, "evidence": []},
        "thermal": {"deterministic_metrics": {}, "evidence": []},
        "carbon": {"deterministic_metrics": {}, "evidence": []},
        "community": {"deterministic_metrics": {}, "evidence": []},
    }

    res = detect_and_resolve_conflicts(baseline, specialist_outputs)
    assert res["status"] == "RESOLVED"
    assert len(res["conflicts"]) == 3

    for c in res["conflicts"]:
        assert c["conflict_id"]
        assert len(c["agents_involved"]) >= 2
        assert len(c["available_alternatives"]) >= 2
        assert c["selected_decision"]
        assert c["reason_for_selection"]
        assert len(c["rejected_alternatives"]) >= 1
        assert len(c["residual_risks"]) >= 1


def test_negotiation_returns_needs_more_data_when_baseline_incomplete():
    res = detect_and_resolve_conflicts({"pue": None}, {"energy": {}, "water": {}})
    assert res["status"] == "NEEDS_MORE_DATA"
    assert "pue" in res["missing_required_fields"]
