from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables / .env."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    APP_NAME: str = "Nhi De Research AI API"
    APP_ENV: str = "development"
    DEBUG: bool = True
    CORS_ORIGINS: list[str] = ["http://localhost:3000", "http://127.0.0.1:3000"]

    # PostgreSQL + pgvector (Async only via asyncpg + Connection Pooling)
    DATABASE_URL: str = (
        "postgresql+asyncpg://nhide:nhide_secret_password@localhost:5432/nhide_research"
    )
    DB_POOL_SIZE: int = 10
    DB_MAX_OVERFLOW: int = 20
    DB_POOL_TIMEOUT: int = 30
    DB_POOL_RECYCLE: int = 1800
    DB_POOL_PRE_PING: bool = True
    DB_WORKER_POOL_SIZE: int = 5
    DB_WORKER_MAX_OVERFLOW: int = 5

    # Redis & Celery
    REDIS_URL: str = "redis://localhost:6379/0"
    CELERY_BROKER_URL: str = "redis://localhost:6379/0"
    CELERY_RESULT_BACKEND: str = "redis://localhost:6379/1"

    # Search & LLM (OpenAI-compatible SDK: supports Gemini, OpenAI, Ollama, etc.)
    SERPER_API_KEY: str = ""
    LLM_API_KEY: str = ""
    LLM_BASE_URL: str = "https://generativelanguage.googleapis.com/v1beta/openai/"
    LLM_MODEL: str = "gemini-2.5-flash"

    # NMF & RAG Parameters (flow.md)
    TFIDF_MAX_FEATURES: int = 10000
    NMF_GLOBAL_COMPONENTS: int = 128
    NMF_PROJECT_TOPICS: int = 6
    NMF_TOP_KEYWORDS: int = 8
    CHUNK_SIZE_TOKENS: int = 500
    CHUNK_OVERLAP_RATIO: float = 0.15
    TOP_K_VECTOR_SEARCH: int = 20
    TOP_K_DIVERSIFIED: int = 6
    NMF_MODEL_DIR: Path = Path("./artifacts/models")
    UPLOAD_DIR: Path = Path("./uploads")


@lru_cache
def get_settings() -> Settings:
    """Return cached Settings instance."""
    return Settings()
