import io
from unittest.mock import AsyncMock, patch

from fastapi.testclient import TestClient
from pypdf import PdfWriter

from app.auth.firebase import get_current_user
from app.db.sqlite import init_sqlite_schema
from app.main import app
from app.rag.chunker import chunk_pages
from app.rag.pdf_extractor import ExtractedPage


def _build_minimal_pdf_bytes(texts: list[str]) -> bytes:
    """Create a valid multi-page PDF with simple Helvetica text streams."""
    writer = PdfWriter()
    for text in texts:
        page = writer.add_blank_page(width=612, height=792)
        safe = text.replace("(", "\\(").replace(")", "\\)")
        stream_data = f"BT /F1 12 Tf 72 720 Td ({safe}) Tj ET".encode("latin-1")
        from pypdf.generic import (
            DecodedStreamObject,
            DictionaryObject,
            NameObject,
        )

        font_dict = DictionaryObject(
            {
                NameObject("/Type"): NameObject("/Font"),
                NameObject("/Subtype"): NameObject("/Type1"),
                NameObject("/BaseFont"): NameObject("/Helvetica"),
            }
        )
        resources = DictionaryObject(
            {NameObject("/Font"): DictionaryObject({NameObject("/F1"): font_dict})}
        )
        page[NameObject("/Resources")] = resources
        content = DecodedStreamObject()
        content.set_data(stream_data)
        page[NameObject("/Contents")] = writer._add_object(content)

    buf = io.BytesIO()
    writer.write(buf)
    return buf.getvalue()


def test_chunk_pages_preserves_page_numbers():
    pages = [
        ExtractedPage(doc_name="guide.pdf", page_number=1, text="A " * 500),
        ExtractedPage(doc_name="guide.pdf", page_number=2, text="B " * 300),
    ]
    chunks = chunk_pages("doc-1", pages, chunk_size=400, chunk_overlap=50)
    assert len(chunks) >= 3
    assert chunks[0].page_number == 1
    assert any(c.page_number == 2 for c in chunks)
    assert all(c.doc_name == "guide.pdf" for c in chunks)


def test_rag_upload_inspect_and_delete(tmp_path, monkeypatch):
    from app.config import settings

    monkeypatch.setattr(settings, "sqlite_path", str(tmp_path / "test.db"))
    monkeypatch.setattr(settings, "chroma_path", str(tmp_path / "chroma"))
    monkeypatch.setattr(settings, "upload_dir", str(tmp_path / "uploads"))

    init_sqlite_schema()
    pdf_bytes = _build_minimal_pdf_bytes(
        [
            "Direct-to-chip liquid cooling lowers data center PUE and water usage.",
            "Heat recovery loops can export 60 percent of thermal load to district heating.",
        ]
    )

    app.dependency_overrides[get_current_user] = lambda: {
        "uid": "rag-test-user",
        "email": "rag@econexus.local",
    }

    async def fake_embed(texts: list[str], batch_size: int = 16):
        return [[0.1] * 768 for _ in texts]

    client = TestClient(app)
    try:
        with patch("app.routers.rag.generate_embeddings", side_effect=AsyncMock(side_effect=fake_embed)):
            upload_resp = client.post(
                "/api/rag/upload",
                files={"file": ("sustainability_test.pdf", pdf_bytes, "application/pdf")},
            )
        assert upload_resp.status_code == 200, upload_resp.text
        uploaded = upload_resp.json()
        doc_id = uploaded["doc_id"]
        assert uploaded["page_count"] == 2
        assert uploaded["chunk_count"] >= 2

        docs_resp = client.get("/api/rag/documents")
        assert docs_resp.status_code == 200
        assert any(d["doc_id"] == doc_id for d in docs_resp.json()["documents"])

        chunks_resp = client.get(f"/api/rag/documents/{doc_id}/chunks")
        assert chunks_resp.status_code == 200
        chunks = chunks_resp.json()["chunks"]
        assert len(chunks) >= 2
        assert {c["page_number"] for c in chunks} == {1, 2}

        del_resp = client.delete(f"/api/rag/documents/{doc_id}")
        assert del_resp.status_code == 200
        assert del_resp.json()["deleted"] is True

        after_resp = client.get(f"/api/rag/documents/{doc_id}/chunks")
        assert after_resp.status_code == 404
    finally:
        app.dependency_overrides.clear()
