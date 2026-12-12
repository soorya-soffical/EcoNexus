"""Persistent ChromaDB vector store for sustainability knowledge base documents."""

from pathlib import Path
from typing import Any

import chromadb

from app.config import settings
from app.rag.chunker import TextChunk
from app.rag.embeddings import EXPECTED_EMBEDDING_DIM

COLLECTION_NAME = "sustainability_docs"


def _get_collection():
    chroma_dir = Path(settings.chroma_path)
    chroma_dir.mkdir(parents=True, exist_ok=True)
    client = chromadb.PersistentClient(path=str(chroma_dir))
    return client.get_or_create_collection(
        name=COLLECTION_NAME,
        metadata={
            "hnsw:space": "cosine",
            "embedding_model": settings.ollama_embed_model,
            "embedding_dimension": EXPECTED_EMBEDDING_DIM,
        },
    )


def get_vector_store_info() -> dict[str, Any]:
    """Return ChromaDB collection and standardized embedding configuration."""
    collection = _get_collection()
    meta = collection.metadata or {}
    return {
        "collection": COLLECTION_NAME,
        "embedding_model": meta.get("embedding_model", settings.ollama_embed_model),
        "embedding_dimension": meta.get("embedding_dimension", EXPECTED_EMBEDDING_DIM),
        "total_chunks": collection.count(),
    }


def _validate_embedding_dim(embeddings: list[list[float]]) -> None:
    for vec in embeddings:
        if len(vec) != EXPECTED_EMBEDDING_DIM:
            raise ValueError(
                f"Expected {EXPECTED_EMBEDDING_DIM}-dimensional embeddings for "
                f"'{COLLECTION_NAME}', got {len(vec)}."
            )


def add_document_chunks(chunks: list[TextChunk], embeddings: list[list[float]]) -> None:
    """Store document chunks and their 768-dim embeddings in ChromaDB."""
    if len(chunks) != len(embeddings):
        raise ValueError("chunks and embeddings length mismatch")
    if not chunks:
        return

    _validate_embedding_dim(embeddings)
    collection = _get_collection()
    collection.add(
        ids=[c.chunk_id for c in chunks],
        embeddings=embeddings,
        documents=[c.text for c in chunks],
        metadatas=[
            {
                "doc_id": c.doc_id,
                "doc_name": c.doc_name,
                "page_number": c.page_number,
                "chunk_index": c.chunk_index,
                "char_start": c.char_start,
                "char_end": c.char_end,
                "source_type": "KNOWLEDGE_BASE",
                "embedding_model": settings.ollama_embed_model,
                "embedding_dimension": EXPECTED_EMBEDDING_DIM,
            }
            for c in chunks
        ],
    )


def get_document_chunks(
    doc_id: str,
    page_number: int | None = None,
) -> list[dict[str, Any]]:
    """Retrieve stored chunks for a document, sorted by page_number and chunk_index."""
    collection = _get_collection()
    where: dict[str, Any] = {"doc_id": doc_id}
    if page_number is not None:
        where = {"$and": [{"doc_id": doc_id}, {"page_number": page_number}]}

    result = collection.get(where=where, include=["documents", "metadatas"])
    ids = result.get("ids") or []
    docs = result.get("documents") or []
    metas = result.get("metadatas") or []

    items = []
    for cid, text, meta in zip(ids, docs, metas):
        items.append(
            {
                "chunk_id": cid,
                "doc_id": meta.get("doc_id"),
                "doc_name": meta.get("doc_name"),
                "page_number": meta.get("page_number"),
                "chunk_index": meta.get("chunk_index"),
                "char_start": meta.get("char_start"),
                "char_end": meta.get("char_end"),
                "text": text,
            }
        )

    items.sort(key=lambda x: (x["page_number"] or 0, x["chunk_index"] or 0))
    return items


def delete_document_vectors(doc_id: str) -> None:
    """Remove all vectors belonging to doc_id from ChromaDB."""
    collection = _get_collection()
    collection.delete(where={"doc_id": doc_id})


def search_similar_chunks(
    query_embedding: list[float],
    top_k: int = 5,
    doc_id: str | None = None,
) -> list[dict[str, Any]]:
    """Query ChromaDB by cosine similarity and return chunks with 0-1 scores."""
    _validate_embedding_dim([query_embedding])
    collection = _get_collection()
    if collection.count() == 0:
        return []

    where = {"doc_id": doc_id} if doc_id else None
    result = collection.query(
        query_embeddings=[query_embedding],
        n_results=min(top_k, collection.count()),
        where=where,
        include=["documents", "metadatas", "distances"],
    )

    ids = (result.get("ids") or [[]])[0]
    docs = (result.get("documents") or [[]])[0]
    metas = (result.get("metadatas") or [[]])[0]
    distances = (result.get("distances") or [[]])[0]

    matches = []
    for cid, text, meta, dist in zip(ids, docs, metas, distances):
        similarity = round(max(0.0, min(1.0, 1.0 - float(dist))), 4)
        matches.append(
            {
                "chunk_id": cid,
                "doc_id": meta.get("doc_id"),
                "doc_name": meta.get("doc_name"),
                "page_number": meta.get("page_number"),
                "chunk_index": meta.get("chunk_index"),
                "score": similarity,
                "text": text,
            }
        )
    return matches
