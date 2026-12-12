"""Local embedding generation via Ollama (nomic-embed-text, 768 dimensions)."""

import httpx

from app.config import settings

EXPECTED_EMBEDDING_DIM = 768


class EmbeddingError(RuntimeError):
    """Raised when Ollama embedding generation fails or returns an unexpected dimension."""


async def generate_embeddings(texts: list[str], batch_size: int = 16) -> list[list[float]]:
    """Generate 768-dim embeddings for a list of texts using Ollama's /api/embed endpoint."""
    if not texts:
        return []

    url = f"{settings.ollama_base_url.rstrip('/')}/api/embed"
    all_embeddings: list[list[float]] = []

    try:
        async with httpx.AsyncClient(timeout=60.0) as client:
            for i in range(0, len(texts), batch_size):
                batch = texts[i : i + batch_size]
                resp = await client.post(
                    url,
                    json={
                        "model": settings.ollama_embed_model,
                        "input": batch,
                    },
                )
                resp.raise_for_status()
                data = resp.json()
                embeddings = data.get("embeddings")
                if not embeddings or len(embeddings) != len(batch):
                    raise EmbeddingError("Ollama returned unexpected embedding count.")

                for vec in embeddings:
                    if len(vec) != EXPECTED_EMBEDDING_DIM:
                        raise EmbeddingError(
                            f"Embedding dimension mismatch from '{settings.ollama_embed_model}': "
                            f"expected {EXPECTED_EMBEDDING_DIM}, got {len(vec)}."
                        )
                all_embeddings.extend(embeddings)
    except httpx.HTTPError as exc:
        raise EmbeddingError(
            f"Could not reach Ollama at {settings.ollama_base_url} for embeddings ({exc}). "
            f"Ensure Ollama is running and '{settings.ollama_embed_model}' is pulled."
        ) from exc

    return all_embeddings
