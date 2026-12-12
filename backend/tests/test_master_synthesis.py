from app.agents.master import validate_pipeline_consistency
from app.rag.report_pdf import generate_analysis_pdf_bytes


def test_master_consistency_validator_flags_untraced_citations():
    baseline = {
        "analysis_id": "run-1",
        "reporting_period_hours": 24.0,
        "electricity_power_kw": 300.0,
        "electricity_energy_kwh": 7200.0,
        "water_volume_litres": 4500.0,
        "pue": 1.25,
        "missing_fields": ["community_heat_demand_profile"],
        "discrepancies": [],
    }
    retrieved = [{"chunk_id": "c1", "doc_name": "guide.pdf", "page_number": 1, "score": 0.9}]
    specialists = {
        "energy": {
            "analysis_id": "run-1",
            "evidence": [{"chunk_id": "c1"}],
            "rejected_citations": [],
        },
        "water": {
            "analysis_id": "run-1",
            "evidence": [{"chunk_id": "fabricated_id"}],
            "rejected_citations": [{"chunk_id": "fake"}],
        },
    }
    rm = {
        "calculation_mode": "deterministic_python",
        "validation_passed": True,
        "assumptions": {"k": 1},
        "first_order_direct": {
            "projected_electricity_kwh_24h": 1000.0,
            "projected_it_kwh_24h": 800.0,
            "grid_carbon_intensity_gco2_per_kwh": 400.0,
            "projected_renewable_share_pct": 50.0,
            "projected_scope2_kgco2_24h": 200.0,
            "projected_cue_kg_co2e_per_kwh": 0.25,
        },
        "calculations": [{"baseline": 100.0, "projected": 80.0, "savings": 20.0}],
    }
    neg = {"status": "RESOLVED"}

    report = validate_pipeline_consistency(
        baseline,
        retrieved,
        specialists,
        {"analysis_id": "run-1"},
        neg,
        rm,
        narrative="Recommendation [insert source] without real citation.",
    )
    assert report["overall_valid"] is False
    assert report["status"] == "NEEDS_REVIEW"
    assert report["checks"]["citations_traceable"] is False
    assert report["checks"]["no_placeholder_citations"] is False
    assert report["checks"]["carbon_calculation_verified"] is True
    assert report["rejected_citations_filtered"] == 1


def test_pdf_report_generation_returns_valid_pdf_bytes():
    pdf_bytes = generate_analysis_pdf_bytes(
        {
            "run_id": "pdf-test-123",
            "status": "completed",
            "created_at": "2026-12-12T00:00:00Z",
            "prompt": "Reduce PUE and WUE.",
            "intent": "Optimize cooling and water efficiency.",
            "final_answer": "Executive Summary: Use closed-loop liquid cooling (SIMULATED).",
            "ripplemind_projection": {
                "first_order_direct": {
                    "baseline_pue": 1.3,
                    "projected_pue": 1.25,
                    "energy_saved_kwh_24h": 500.0,
                    "baseline_wue_l_per_kwh": 0.8,
                    "projected_wue_l_per_kwh": 0.65,
                    "water_saved_liters_24h": 400.0,
                    "baseline_cue_kg_co2e_per_kwh": 0.25,
                    "projected_cue_kg_co2e_per_kwh": 0.22,
                    "scope2_saved_kgco2_24h": 120.0,
                }
            },
            "citations": [{"doc_name": "guide.pdf", "page_number": 4, "chunk_id": "c1", "score": 0.91}],
        }
    )
    assert pdf_bytes.startswith(b"%PDF-")
    assert len(pdf_bytes) > 1000

    import io
    from pypdf import PdfReader

    txt = "\n".join(p.extract_text() or "" for p in PdfReader(io.BytesIO(pdf_bytes)).pages)
    assert "EcoNexus AI" in txt
    assert "**" not in txt
    assert "Retrieved RAG Source Citations" in txt
