from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict


BASE_DIR = Path(__file__).resolve().parent.parent.parent


class Settings(BaseSettings):
    """Application configuration loaded from backend/.env and environment."""

    app_name: str = "EcoNexus AI"
    environment: str = "development"

    sqlite_path: str = str(BASE_DIR / "data" / "econexus.db")
    chroma_path: str = str(BASE_DIR / "data" / "chroma_db")
    upload_dir: str = str(BASE_DIR / "data" / "uploads")

    ollama_base_url: str = "http://localhost:11434"
    ollama_chat_model: str = "llama3.2:3b"
    ollama_embed_model: str = "nomic-embed-text"

    # Optional cloud OpenAI-compatible LLM (e.g. Groq free tier) for hosted deployment
    llm_provider: str = "ollama"
    llm_api_key: str = ""
    llm_base_url: str = "https://api.groq.com/openai/v1"
    llm_model: str = "llama-3.1-8b-instant"

    cors_origins: str = "http://localhost:5173"

    firebase_service_account_path: str = ""
    firebase_service_account_json: str = ""
    firebase_project_id: str = ""

    model_config = SettingsConfigDict(
        env_file=str(Path(__file__).resolve().parent.parent / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


settings = Settings()
