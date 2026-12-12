import json
from unittest.mock import AsyncMock, patch

from fastapi.testclient import TestClient

from app.auth.firebase import get_current_user
from app.db.seed import seed_simulated_datacenter
from app.main import app


def test_live_sse_pipeline_and_persistence():
    seed_simulated_datacenter()

    app.dependency_overrides[get_current_user] = lambda: {
        "uid": "sse-test-user",
        "email": "sse@econexus.local",
    }

    async def fake_intent(prompt: str) -> str:
        return "Balance facility PUE and water usage."

    async def fake_domains(prompt: str, available_domains=None):
        return ["energy", "water", "carbon"]

    async def fake_embed(texts: list[str], batch_size: int = 16):
        return [[0.1] * 768 for _ in texts]

    async def fake_specialist(domain: str, prompt: str, snapshot, retrieved_chunks, **_kwargs):
        return {
            "agent_id": f"{domain}_specialist",
            "domain": domain,
            "title": f"{domain.title()} Specialist",
            "deterministic_metrics": {"data_label": "SIMULATED", "pue": snapshot["pue"]},
            "analysis": f"{domain.title()} analysis based on SIMULATED telemetry.",
            "recommendations": [f"Optimize {domain}"],
            "evidence": [],
            "constraints": [],
            "dependencies": [],
            "potential_conflicts": [],
            "limitations": [],
        }

    async def fake_negotiation(prompt: str, shared_memory, specialist_outputs, **_kwargs):
        return {
            "tradeoffs_identified": ["Lower PUE vs higher evaporative WUE"],
            "agreed_strategy": "Use liquid cooling + deferrable AI load shifting.",
            "deferred_options": ["Peak evaporative cooling"],
            "priority_order": ["water", "energy", "carbon"],
        }

    async def fake_synthesis(**_kwargs):
        return (
            "Recommendation (SIMULATED): Shift deferrable AI training and reduce WUE.",
            {"overall_valid": True, "checks": {"same_baseline": True}, "flagged_issues": []},
        )

    client = TestClient(app)
    try:
        with (
            patch("app.agents.graph.extract_intent_with_llm", side_effect=AsyncMock(side_effect=fake_intent)),
            patch("app.agents.graph.classify_domains_with_llm", side_effect=AsyncMock(side_effect=fake_domains)),
            patch("app.rag.retriever.generate_embeddings", side_effect=AsyncMock(side_effect=fake_embed)),
            patch("app.agents.graph.run_specialist_agent", side_effect=AsyncMock(side_effect=fake_specialist)),
            patch("app.agents.graph.run_negotiation_engine", side_effect=AsyncMock(side_effect=fake_negotiation)),
            patch("app.agents.graph.synthesize_final_recommendation", side_effect=AsyncMock(side_effect=fake_synthesis)),
        ):
            with client.stream(
                "POST",
                "/api/analysis/run",
                json={"prompt": "How can we lower PUE and water use?"},
            ) as resp:
                assert resp.status_code == 200
                raw_text = "".join(resp.iter_text())

        assert "event: pipeline_started" in raw_text
        assert "event: step_started" in raw_text
        assert "event: step_completed" in raw_text
        assert "event: pipeline_completed" in raw_text

        run_id = None
        for frame in raw_text.split("\n\n"):
            if frame.startswith("event: pipeline_completed"):
                data_line = [l for l in frame.split("\n") if l.startswith("data:")][0]
                payload = json.loads(data_line[5:].strip())
                run_id = payload["run_id"]
                assert payload["selected_domains"] == ["energy", "water", "carbon"]
                assert payload["negotiation_summary"]["agreed_strategy"]
                assert payload["ripplemind_projection"]["calculation_mode"] == "deterministic_python"

        assert run_id is not None

        saved_resp = client.get(f"/api/analysis/{run_id}")
        assert saved_resp.status_code == 200
        saved = saved_resp.json()
        assert saved["status"] == "completed"
        assert len(saved["steps"]) == 8
        assert saved["ripplemind_projection"]["data_label"] == "SIMULATED"
        assert all(s["duration_ms"] is not None for s in saved["steps"])
    finally:
        app.dependency_overrides.clear()
