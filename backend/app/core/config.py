"""Application settings, loaded from environment variables and an optional .env file."""
from functools import lru_cache

from pydantic import SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    # Application
    app_name: str = "RAG Document API"
    environment: str = "local"
    log_level: str = "INFO"
    cors_origins: list[str] = ["http://localhost:5173"]
    default_session_id: str = "guest"

    # Database
    database_url: str = "postgresql+asyncpg://rag:rag@localhost:5432/rag"
    db_pool_size: int = 10
    db_max_overflow: int = 10

    # LLM / embeddings (OpenAI or any OpenAI-compatible endpoint)
    openai_api_key: SecretStr = SecretStr("")
    openai_base_url: str | None = None
    chat_model: str = "gpt-4o-mini"
    chat_temperature: float = 0.2
    llm_timeout_seconds: float = 60.0
    llm_max_retries: int = 3

    embedding_api_key: SecretStr | None = None
    embedding_base_url: str | None = None
    embedding_model: str = "text-embedding-3-small"
    embedding_dimensions: int = 1536
    embedding_batch_size: int = 64
    embedding_concurrency: int = 4

    # Chunking & retrieval
    chunk_size: int = 1200
    chunk_overlap: int = 200
    top_k: int = 5
    candidate_pool: int = 20
    min_similarity: float = 0.2
    max_history_turns: int = 6

    # Ingestion
    max_upload_mb: int = 25
    max_concurrent_ingestions: int = 2
    stale_processing_minutes: int = 15

    @model_validator(mode="after")
    def _validate_chunking(self) -> "Settings":
        if self.chunk_overlap >= self.chunk_size // 2:
            raise ValueError("CHUNK_OVERLAP must be smaller than half of CHUNK_SIZE")
        return self

    @property
    def max_upload_bytes(self) -> int:
        return self.max_upload_mb * 1024 * 1024


@lru_cache
def get_settings() -> Settings:
    return Settings()
