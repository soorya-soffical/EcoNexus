from app.rag.retriever import validate_citations


def test_validate_citations_rejects_fabricated_sources():
    retrieved = [
        {
            "chunk_id": "doc1_p4_c0",
            "doc_name": "best-practice-guide-data-center-design_0.pdf",
            "page_number": 4,
            "score": 0.89,
            "text": "Liquid cooling reduces chiller power demand.",
        }
    ]

    candidates = [
        {"chunk_id": "doc1_p4_c0", "doc_name": "best-practice-guide-data-center-design_0.pdf", "page_number": 4},
        {"chunk_id": "fake_id", "doc_name": "invented_report.pdf", "page_number": 99},
        {"doc_name": "best-practice-guide-data-center-design_0.pdf", "page_number": 42},
    ]

    valid, rejected = validate_citations(candidates, retrieved)
    assert len(valid) == 1
    assert valid[0]["chunk_id"] == "doc1_p4_c0"
    assert len(rejected) == 2
