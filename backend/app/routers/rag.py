import hashlib
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile
from pydantic import BaseModel, Field

from app.auth.firebase import get_current_user
from app.config import settings
from app.db.sqlite import get_sqlite_connection
from app.rag.chunker import chunk_pages
from app.rag.embeddings import EXPECTED_EMBEDDING_DIM, EmbeddingError, generate_embeddings
from app.rag.llm import LLMError
from app.rag.pdf_extractor import extract_pdf_pages
from app.rag.retriever import retrieve_and_answer
from app.rag.vector_store import (
    add_document_chunks,
    delete_document_vectors,
    get_document_chunks,
    get_vector_store_info,
)

router = APIRouter(prefix="/api/rag", tags=["rag"])


class RagQueryRequest(BaseModel):
    query: str = Field(..., min_length=2, max_length=2000)
    top_k: int = Field(default=5, ge=1, le=15)
    doc_id: str | None = None


@router.post("/upload")
async def upload_pdf(
    file: UploadFile = File(...),
    current_user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    """Upload a sustainability PDF, extract text per page, chunk, embed, and index."""
    filename = Path(file.filename or "document.pdf").name
    if not filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Only PDF files are supported.")

    raw_bytes = await file.read()
    if not raw_bytes:
        raise HTTPException(status_code=400, detail="Uploaded PDF file is empty.")

    doc_id = str(uuid.uuid4())
    file_hash = hashlib.sha256(raw_bytes).hexdigest()

    upload_dir = Path(settings.upload_dir)
    upload_dir.mkdir(parents=True, exist_ok=True)
    saved_path = upload_dir / f"{doc_id}_{filename}"
    saved_path.write_bytes(raw_bytes)

    try:
        total_pages, extracted_pages = extract_pdf_pages(saved_path, doc_name=filename)
        if not extracted_pages:
            raise HTTPException(
                status_code=400,
                detail="No extractable text found in PDF (scanned image-only PDFs are not supported yet).",
            )

        chunks = chunk_pages(doc_id=doc_id, pages=extracted_pages)
        if not chunks:
            raise HTTPException(status_code=400, detail="Failed to produce text chunks from PDF.")

        embeddings = await generate_embeddings([c.text for c in chunks])
        add_document_chunks(chunks, embeddings)

        uploaded_at = datetime.now(timezone.utc).isoformat()
        conn = get_sqlite_connection()
        try:
            conn.execute(
                """
                INSERT INTO indexed_documents
                (id, filename, file_hash, page_count, chunk_count, uploaded_by_uid, uploaded_at, status)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    doc_id,
                    filename,
                    file_hash,
                    total_pages,
                    len(chunks),
                    current_user["uid"],
                    uploaded_at,
                    "indexed",
                ),
            )
            conn.commit()
        finally:
            conn.close()

        return {
            "doc_id": doc_id,
            "filename": filename,
            "page_count": total_pages,
            "chunk_count": len(chunks),
            "embedding_model": settings.ollama_embed_model,
            "embedding_dimension": EXPECTED_EMBEDDING_DIM,
            "uploaded_at": uploaded_at,
            "status": "indexed",
        }
    except EmbeddingError as exc:
        saved_path.unlink(missing_ok=True)
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except HTTPException:
        saved_path.unlink(missing_ok=True)
        raise
    except Exception as exc:
        saved_path.unlink(missing_ok=True)
        raise HTTPException(status_code=500, detail=f"Failed to index PDF: {exc}") from exc


@router.get("/documents")
def list_documents(
    _: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    """List all indexed sustainability PDFs."""
    conn = get_sqlite_connection()
    try:
        rows = conn.execute(
            """
            SELECT id AS doc_id, filename, file_hash, page_count, chunk_count,
                   uploaded_by_uid, uploaded_at, status
            FROM indexed_documents
            ORDER BY uploaded_at DESC
            """
        ).fetchall()
        return {
            "documents": [dict(r) for r in rows],
            "vector_store": get_vector_store_info(),
        }
    finally:
        conn.close()


@router.get("/documents/{doc_id}/chunks")
def list_document_chunks(
    doc_id: str,
    page: int | None = Query(default=None, ge=1),
    _: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    """Inspect chunks and page metadata stored in ChromaDB for a document."""
    conn = get_sqlite_connection()
    try:
        doc_row = conn.execute(
            "SELECT id, filename, page_count, chunk_count FROM indexed_documents WHERE id = ?",
            (doc_id,),
        ).fetchone()
        if not doc_row:
            raise HTTPException(status_code=404, detail="Document not found")
    finally:
        conn.close()

    chunks = get_document_chunks(doc_id=doc_id, page_number=page)
    return {
        "doc_id": doc_row["id"],
        "doc_name": doc_row["filename"],
        "page_count": doc_row["page_count"],
        "total_chunks": doc_row["chunk_count"],
        "chunks": chunks,
    }


@router.delete("/documents/{doc_id}")
def delete_document(
    doc_id: str,
    _: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    """Delete a document from ChromaDB, SQLite metadata, and local upload storage."""
    conn = get_sqlite_connection()
    try:
        doc_row = conn.execute(
            "SELECT id, filename FROM indexed_documents WHERE id = ?",
            (doc_id,),
        ).fetchone()
        if not doc_row:
            raise HTTPException(status_code=404, detail="Document not found")

        delete_document_vectors(doc_id)
        conn.execute("DELETE FROM indexed_documents WHERE id = ?", (doc_id,))
        conn.commit()
    finally:
        conn.close()

    upload_dir = Path(settings.upload_dir)
    if upload_dir.exists():
        for f in upload_dir.glob(f"{doc_id}_*"):
            f.unlink(missing_ok=True)

    return {"deleted": True, "doc_id": doc_id}


@router.post("/query")
async def query_knowledge_base(
    payload: RagQueryRequest,
    _: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    """Run semantic similarity search in ChromaDB and generate a grounded answer."""
    try:
        return await retrieve_and_answer(
            query=payload.query,
            top_k=payload.top_k,
            doc_id=payload.doc_id,
        )
    except (EmbeddingError, LLMError) as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"RAG query failed: {exc}") from exc
