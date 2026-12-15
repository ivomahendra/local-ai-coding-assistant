"""Application configuration loaded from environment variables."""

from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Runtime settings; secrets must be supplied through the local environment."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "local-ai-coding-assistant"
    app_env: str = "development"
    app_host: str = "127.0.0.1"
    app_port: int = Field(default=8765, ge=1, le=65535)
    app_log_level: str = "INFO"

    ollama_base_url: str = "http://127.0.0.1:11434"
    ollama_default_model: str = "qwen3.5:9b"
    ollama_embedding_model: str = "nomic-embed-text:latest"
    ollama_request_timeout_seconds: int = Field(default=180, ge=1)
    ollama_embedding_timeout_seconds: int = Field(default=60, ge=1)

    app_data_dir: Path = Path("./data")
    sqlite_path: Path = Path("./data/assistant.sqlite3")
    qdrant_path: Path = Path("./data/qdrant")
    qdrant_collection_name: str = "knowledge_chunks"

    rag_top_k: int = Field(default=8, ge=1, le=100)
    rag_score_threshold: float = Field(default=0.35, ge=0.0, le=1.0)
    browser_research_enabled: bool = False


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached settings for the current process."""

    return Settings()
