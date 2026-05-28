"""
backend/app/services/embedding_service.py
Sentence-transformers embedding service.
- Thread-safe lazy singleton model loading
- Batch and single embedding support
- CPU-optimized for 16GB RAM laptop
- Model configurable through settings
"""
from __future__ import annotations

import threading
import time
from dataclasses import dataclass
from typing import Any

import numpy as np
from sentence_transformers import SentenceTransformer

from app.config.settings import Settings, get_settings
from app.core.exceptions import EmbeddingError
from app.core.logging import logger
from app.rag.chunker import TextChunk


# ── Domain types ──────────────────────────────────────────────────────────────

@dataclass(frozen=True, slots=True)
class EmbeddedChunk:
    """
    Immutable pairing of a TextChunk with its embedding vector.

    Attributes:
        chunk:     The originating TextChunk.
        embedding: Float32 numpy array — shape (embedding_dim,).
        model:     Name of the model that produced this embedding.
    """

    chunk: TextChunk
    embedding: np.ndarray
    model: str

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, EmbeddedChunk):
            return NotImplemented
        return (
            self.chunk == other.chunk
            and np.array_equal(self.embedding, other.embedding)
            and self.model == other.model
        )

    def __hash__(self) -> int:  # type: ignore[override]
        return hash((self.chunk, self.model, self.embedding.tobytes()))


@dataclass(frozen=True, slots=True)
class EmbeddingServiceStatus:
    """Runtime status snapshot of the embedding service."""

    model_name: str
    embedding_dim: int
    is_loaded: bool
    device: str


# ── Model registry ────────────────────────────────────────────────────────────

class _EmbeddingModelRegistry:
    """
    Process-scoped, thread-safe registry.
    Each model name is loaded at most once per process lifetime.
    """

    def __init__(self) -> None:
        self._models: dict[str, SentenceTransformer] = {}
        self._lock = threading.Lock()

    def get(self, model_name: str, device: str) -> SentenceTransformer:
        if model_name not in self._models:
            with self._lock:
                if model_name not in self._models:  # double-checked
                    self._models[model_name] = self._load(model_name, device)
        return self._models[model_name]

    def is_loaded(self, model_name: str) -> bool:
        return model_name in self._models

    @staticmethod
    def _load(model_name: str, device: str) -> SentenceTransformer:
        logger.info(
            "Loading embedding model | model={m} device={d}",
            m=model_name,
            d=device,
        )
        t0 = time.perf_counter()
        try:
            model = SentenceTransformer(model_name, device=device)
        except Exception as exc:
            raise EmbeddingError(
                f"Failed to load embedding model '{model_name}'.",
                detail=str(exc),
            ) from exc

        elapsed = time.perf_counter() - t0
        dim = model.get_sentence_embedding_dimension()
        logger.info(
            "Embedding model loaded | model={m} dim={dim} elapsed={e:.2f}s",
            m=model_name,
            dim=dim,
            e=elapsed,
        )
        return model


_registry = _EmbeddingModelRegistry()


# ── Service ───────────────────────────────────────────────────────────────────

class EmbeddingService:
    """
    Generates sentence embeddings for TextChunks using sentence-transformers.
    """

    # BGE models benefit from a query prefix during retrieval; not at index time
    _INDEX_PREFIX: str = ""
    _QUERY_PREFIX: str = "Represent this sentence for searching relevant passages: "

    def __init__(self, settings: Settings | None = None) -> None:
        self._settings: Settings = settings or get_settings()
        self._model_name: str = self._settings.embedding_model
        self._device: str = self._settings.embedding_device

    # ── Public API ────────────────────────────────────────────────────────────

    def embed_chunks(self, chunks: list[TextChunk]) -> list[EmbeddedChunk]:
        """
        Generate embeddings for a list of TextChunks in a single batch pass.

        Args:
            chunks: List of TextChunk objects to embed.

        Returns:
            List of EmbeddedChunk — same order as input, one-to-one mapping.

        Raises:
            EmbeddingError: on model or inference failure.
        """
        if not chunks:
            logger.warning("embed_chunks called with empty list")
            return []

        model = self._get_model()
        texts = [self._INDEX_PREFIX + c.text for c in chunks]

        logger.info(
            "Generating embeddings | chunks={n} model={m}",
            n=len(chunks),
            m=self._model_name,
        )

        t0 = time.perf_counter()
        try:
            raw: Any = model.encode(
                texts,
                batch_size=self._batch_size(),
                normalize_embeddings=True,   # L2-normalize for cosine similarity
                show_progress_bar=False,
                convert_to_numpy=True,
            )
        except Exception as exc:
            raise EmbeddingError(
                "Batch embedding generation failed.",
                detail=str(exc),
            ) from exc

        embeddings: np.ndarray = np.array(raw, dtype=np.float32)
        elapsed = time.perf_counter() - t0

        logger.info(
            "Embeddings generated | chunks={n} shape={shape} elapsed={e:.2f}s",
            n=len(chunks),
            shape=embeddings.shape,
            e=elapsed,
        )

        return [
            EmbeddedChunk(
                chunk=chunk,
                embedding=embeddings[i],
                model=self._model_name,
            )
            for i, chunk in enumerate(chunks)
        ]

    def embed_query(self, query: str) -> np.ndarray:
        """
        Generate a single query embedding with the BGE query prefix applied.

        Args:
            query: User's natural language question.

        Returns:
            L2-normalized float32 numpy array of shape (embedding_dim,).

        Raises:
            EmbeddingError: on model or inference failure.
        """
        if not query.strip():
            raise EmbeddingError("Cannot embed an empty query.")

        model = self._get_model()
        prefixed = self._QUERY_PREFIX + query.strip()

        try:
            vector: Any = model.encode(
                prefixed,
                normalize_embeddings=True,
                convert_to_numpy=True,
            )
        except Exception as exc:
            raise EmbeddingError(
                "Query embedding generation failed.",
                detail=str(exc),
            ) from exc

        return np.array(vector, dtype=np.float32)

    def warm_up(self) -> None:
        """Pre-load the embedding model. Call during application startup."""
        self._get_model()
        logger.info("Embedding model warmed up | model={m}", m=self._model_name)

    def status(self) -> EmbeddingServiceStatus:
        """Return current service status — useful for health checks."""
        loaded = _registry.is_loaded(self._model_name)
        dim = 0
        if loaded:
            model = _registry.get(self._model_name, self._device)
            dim = model.get_sentence_embedding_dimension() or 0
        return EmbeddingServiceStatus(
            model_name=self._model_name,
            embedding_dim=dim,
            is_loaded=loaded,
            device=self._device,
        )

    # ── Private helpers ───────────────────────────────────────────────────────

    def _get_model(self) -> SentenceTransformer:
        return _registry.get(self._model_name, self._device)

    def _batch_size(self) -> int:
        """
        Conservative batch size for CPU inference on a 16GB RAM laptop.
        BGE-small-en is ~33MB; 32 is comfortably within memory budget.
        """
        return 32
