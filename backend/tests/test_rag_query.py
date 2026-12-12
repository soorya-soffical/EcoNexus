from unittest.mock import AsyncMock, patch

from fastapi.testclient import TestClient

from app.auth.firebase import get_current_user
from app.db.sqlite import init_sqlite_schema
from app.main import app
from tests.test_rag_ingestion import _build_minimal_pdf_bytes


def test_rag_query_returns_grounded_citations(tmp_path, monkeypatch):
    from app.config import settings

    monkeypatch.setattr(settings, "sqlite_path", str(tmp_path / "test.db"))
    monkeypatch.setattr(settings, "chroma_path", str(tmp_path / "chroma"))
    monkeypatch.setattr(settings, "upload_dir", str(tmp_path / "uploads"))

    init_sqlite_schema()
    pdf_bytes = _build_minimal_pdf_bytes(
        [
            "Evaporative cooling reduces electricity use but increases WUE in arid regions.",
        ]
    )

    app.dependency_overrides[get_current_user] = lambda: {
        "uid": "rag-query-user",
        "email": "query@econexus.local",
    }

    async def fake_embed(texts: list[str], batch_size: int = 16):
        return [[0.25] * 768 for _ in texts]

    async def fake_chat(system_prompt: str, user_prompt: str, **_kwargs):
        assert "Evaporative cooling reduces electricity use" in user_prompt
        return (
            "Evaporative cooling lowers electricity demand at the cost of higher WUE "
            "[Source: arid_cooling.pdf, Page 1]."
        )

    client = TestClient(app)
    doc_id = None
    try:
        with patch("app.routers.rag.generate_embeddings", side_effect=AsyncMock(side_effect=fake_embed)):
            up = client.post(
                "/api/rag/upload",
                files={"file": ("arid_cooling.pdf", pdf_bytes, "application/pdf")},
            )
        assert up.status_code == 200
        doc_id = up.json()["doc_id"]

        with (
            patch("app.rag.retriever.generate_embeddings", side_effect=AsyncMock(side_effect=fake_embed)),
            patch("app.rag.retriever.generate_chat_completion", side_effect=AsyncMock(side_effect=fake_chat)),
        ):
            q_resp = client.post(
                "/api/rag/query",
                json={"query": "How does evaporative cooling affect WUE?", "top_k": 3, "doc_id": doc_id},
            )

        assert q_resp.status_code == 200, q_resp.text
        data = q_resp.json()
        assert "[Source: arid_cooling.pdf, Page 1]" in data["answer"]
        assert len(data["retrieved_chunks"]) == 1
        chunk = data["retrieved_chunks"][0]
        assert chunk["doc_name"] == "arid_cooling.pdf"
        assert chunk["page_number"] == 1
        assert 0.0 <= chunk["score"] <= 1.0
    finally:
        if doc_id:
            client.delete(f"/api/rag/documents/{doc_id}")
        app.dependency_overrides.clear()
