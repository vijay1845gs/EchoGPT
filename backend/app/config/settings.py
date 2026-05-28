"""
backend/app/config/settings.py
Central configuration — loaded once at startup via lru_cache.
"""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # ── Application ───────────────────────────────────────────────────────────
    app_name: str = "WhisperAI"
    app_env: Literal["development", "staging", "production"] = "development"
    app_version: str = "0.1.0"
    debug: bool = False

    # ── Server ────────────────────────────────────────────────────────────────
    host: str = "0.0.0.0"
    port: int = 8000
    allowed_origins: list[str] = ["http://localhost:5173", "http://127.0.0.1:5173"]

    # ── Whisper ───────────────────────────────────────────────────────────────
    whisper_model: Literal["tiny", "base", "small", "medium", "large"] = "base"
    whisper_device: Literal["cpu", "cuda"] = "cpu"
    whisper_language: str = "en"

    # ── Ollama ────────────────────────────────────────────────────────────────
    ollama_base_url: str = "http://localhost:11434"
    ollama_model: str = "qwen2.5:3b"
    ollama_timeout: int = 300

    # ── Embeddings ────────────────────────────────────────────────────────────
    embedding_model: str = "BAAI/bge-small-en"
    embedding_device: Literal["cpu", "cuda"] = "cpu"

    # ── ChromaDB ──────────────────────────────────────────────────────────────
    chroma_persist_dir: Path = Path("./storage/chroma")
    chroma_collection_prefix: str = "whisperai"

    # ── RAG ───────────────────────────────────────────────────────────────────
    chunk_size: int = 500
    chunk_overlap: int = 100
    retrieval_top_k: int = 4

    # ── Storage ───────────────────────────────────────────────────────────────
    storage_audio_dir: Path = Path("./storage/audio")
    storage_transcripts_dir: Path = Path("./storage/transcripts")
    storage_embeddings_dir: Path = Path("./storage/embeddings")

    # ── Upload limits ─────────────────────────────────────────────────────────
    max_upload_size_mb: int = 200
    allowed_audio_extensions: list[str] = [".mp3", ".wav", ".m4a", ".ogg", ".flac"]

    # ── Logging ───────────────────────────────────────────────────────────────
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"] = "INFO"
    log_dir: Path = Path("./logs")

    # ── Derived ───────────────────────────────────────────────────────────────
    @field_validator("allowed_origins", "allowed_audio_extensions", mode="before")
    @classmethod
    def _split_csv(cls, v: str | list) -> list[str]:
        if isinstance(v, str):
            return [item.strip() for item in v.split(",") if item.strip()]
        return v

    @model_validator(mode="after")
    def _ensure_directories(self) -> "Settings":
        for path in (
            self.storage_audio_dir,
            self.storage_transcripts_dir,
            self.storage_embeddings_dir,
            self.chroma_persist_dir,
            self.log_dir,
        ):
            path.mkdir(parents=True, exist_ok=True)
        return self

    @property
    def max_upload_size_bytes(self) -> int:
        return self.max_upload_size_mb * 1024 * 1024

    @property
    def is_production(self) -> bool:
        return self.app_env == "production"


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached singleton Settings instance."""
    return Settings()
