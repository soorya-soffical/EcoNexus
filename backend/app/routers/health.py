from pathlib import Path
from typing import Any

import chromadb
import httpx
from fastapi import APIRouter

from app.auth.firebase import firebase_status
from app.config import settings
from app.db.sqlite import check_sqlite_health

router = APIRouter(prefix="/api", tags=["health"])


def check_chromadb_health() -> dict[str, Any]:
    """Verify persistent ChromaDB directory can be opened."""
    try:
        chroma_dir = Path(settings.chroma_path)
        chroma_dir.mkdir(parents=True, exist_ok=True)
        client = chromadb.PersistentClient(path=str(chroma_dir))
        collections = client.list_collections()
        return {
            "status": "ok",
            "path": str(chroma_dir),
            "collection_count": len(collections),
        }
    except Exception as exc:
        return {"status": "error", "error": str(exc)}


async def check_ollama_health() -> dict[str, Any]:
    """Verify local Ollama server is reachable and check required models."""
    url = f"{settings.ollama_base_url.rstrip('/')}/api/tags"
    try:
        async with httpx.AsyncClient(timeout=2.5) as client:
            resp = await client.get(url)
            resp.raise_for_status()
            data = resp.json()
            installed = [m.get("name", "") for m in data.get("models", [])]

            def has_model(target: str) -> bool:
                return any(
                    name == target or name.startswith(f"{target}:")
                    for name in installed
                )

            chat_ready = has_model(settings.ollama_chat_model)
            embed_ready = has_model(settings.ollama_embed_model)
            return {
                "status": "ok",
                "base_url": settings.ollama_base_url,
                "chat_model": settings.ollama_chat_model,
                "chat_model_ready": chat_ready,
                "embed_model": settings.ollama_embed_model,
                "embed_model_ready": embed_ready,
                "models_ready": chat_ready and embed_ready,
            }
    except Exception as exc:
        return {
            "status": "unreachable",
            "base_url": settings.ollama_base_url,
            "models_ready": False,
            "error": str(exc),
        }


@router.get("/health")
async def health_check() -> dict[str, Any]:
    """Return readiness of SQLite, ChromaDB, Ollama, and Firebase Admin."""
    sqlite_info = check_sqlite_health()
    chroma_info = check_chromadb_health()
    ollama_info = await check_ollama_health()
    fb_info = firebase_status()

    core_ok = sqlite_info["status"] == "ok" and chroma_info["status"] == "ok"
    return {
        "status": "ok" if core_ok else "degraded",
        "app": settings.app_name,
        "sqlite": sqlite_info,
        "chromadb": chroma_info,
        "ollama": ollama_info,
        "firebase_admin": fb_info,
    }
