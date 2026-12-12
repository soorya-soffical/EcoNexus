import chromadb

from app.config import settings
from app.db.operational_context import build_operational_baseline
from app.db.sqlite import get_sqlite_connection


def test_persistence_of_operational_and_indexed_documents():
    # Verify operational data persists in SQLite
    baseline = build_operational_baseline(analysis_id="persist-check-1")
    assert baseline.server_count == 11
    assert baseline.electricity_energy_kwh > 0

    # Verify indexed documents in SQLite match persistent ChromaDB collection
    conn = get_sqlite_connection()
    try:
        rows = conn.execute(
            "SELECT id, filename, chunk_count FROM indexed_documents WHERE status = 'indexed'"
        ).fetchall()
    finally:
        conn.close()

    expected_chunks = sum(int(r["chunk_count"]) for r in rows)
    fresh_chroma = chromadb.PersistentClient(path=settings.chroma_path)
    col = fresh_chroma.get_collection("sustainability_docs")
    assert col.count() == expected_chunks
    assert col.metadata.get("embedding_dimension") == 768
