from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Runtime configuration. Every value can be overridden with an env var."""

    app_name: str = "Saathi"

    # Paths are relative to the process working directory. In Docker that is /app.
    data_dir: Path = Path("data")
    knowledge_dir: Path = Path("knowledge")
    frontend_dir: Path = Path("frontend")

    # Vector database. If qdrant_url is empty, qdrant-client runs in embedded mode.
    qdrant_url: str | None = None
    qdrant_api_key: str | None = None
    qdrant_path: Path = Path("data/qdrant")
    qdrant_collection_prefix: str = "saathi"

    # Embeddings. bge-m3 (Ollama) is multilingual and produces 1024 dimensions.
    embedding_provider: str = "auto"  # auto | ollama | openai | hash
    embedding_model: str = "bge-m3"
    embedding_dim: int = 1024
    ollama_embed_model: str = "bge-m3"

    # Local LLM through Ollama.
    ollama_url: str = "http://localhost:11434"
    ollama_chat_model: str = "qwen2.5:3b"

    # Cloud fallback through any OpenAI-compatible API.
    llm_provider: str = "auto"  # auto | ollama | openai | fallback
    openai_base_url: str = "https://api.openai.com/v1"
    openai_api_key: str | None = None
    openai_model: str = "gpt-4o-mini"
    openai_embed_model: str = "text-embedding-3-small"

    # Speech to text (local faster-whisper).
    stt_provider: str = "auto"  # auto | none
    whisper_model: str = "small"
    whisper_device: str = "auto"
    whisper_compute_type: str = "int8"

    # Retrieval / conversation limits.
    max_history_turns: int = 8
    top_k_knowledge: int = 4
    top_k_history: int = 4
    request_timeout: float = 90.0
    embedding_timeout: float = 60.0
    max_audio_bytes: int = 15 * 1024 * 1024

    cors_origins: str = "*"

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @property
    def cors_origin_list(self) -> list[str]:
        raw = self.cors_origins.strip()
        if not raw or raw == "*":
            return ["*"]
        return [origin.strip() for origin in raw.split(",") if origin.strip()]

    @property
    def knowledge_collection(self) -> str:
        return f"{self.qdrant_collection_prefix}_knowledge"

    @property
    def history_collection(self) -> str:
        return f"{self.qdrant_collection_prefix}_history"


@lru_cache
def get_settings() -> Settings:
    return Settings()
