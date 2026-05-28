"""
backend/app/rag/retriever.py
Semantic retrieval orchestrator.
Composes EmbeddingService + ChromaService into a clean retrieval interface.
"""
from __future__ import annotations

from dataclasses import dataclass

from app.config.settings import Settings, get_settings
from app.core.exceptions import RetrievalError
from app.core.logging import logger
from app.models.document import RetrievalResult, RetrievedChunk
from app.services.chroma_service import ChromaService
from app.services.embedding_service import EmbeddingService


# ── Config ────────────────────────────────────────────────────────────────────

_DEFAULT_SIMILARITY_THRESHOLD: float = 0.30  # below this score = noise


# ── Retriever ─────────────────────────────────────────────────────────────────

class Retriever:
    """
    Orchestrates the full retrieval flow:
      query → embed → search ChromaDB → filter by score → ordered result.

    Designed to be stateless between calls; services are injected for
    testability and reuse.
    """

    def __init__(
        self,
        embedding_service: EmbeddingService | None = None,
        chroma_service: ChromaService | None = None,
        settings: Settings | None = None,
    ) -> None:
        self._settings: Settings = settings or get_settings()
        self._embedder: EmbeddingService = embedding_service or EmbeddingService(self._settings)
        self._chroma: ChromaService = chroma_service or ChromaService(self._settings)

    # ── Public API ────────────────────────────────────────────────────────────

    def retrieve(
        self,
        query: str,
        source_id: str | None = None,
        top_k: int | None = None,
        similarity_threshold: float = _DEFAULT_SIMILARITY_THRESHOLD,
    ) -> RetrievalResult:
        """
        Full retrieval pipeline: embed query → semantic search → filter.

        Args:
            query:                Natural language user question.
            source_id:            Restrict retrieval to a single source.
                                  Pass None to search across all sources.
            top_k:                Maximum chunks to return after filtering.
                                  Defaults to settings.retrieval_top_k.
            similarity_threshold: Minimum cosine similarity score [0, 1].
                                  Chunks below this are dropped as noise.

        Returns:
            RetrievalResult — always returns safely, even when empty.

        Raises:
            RetrievalError: on embedding or ChromaDB failure.
        """
        query = query.strip()
        if not query:
            raise RetrievalError("Query must not be empty.")

        k = top_k or self._settings.retrieval_top_k

        logger.info(
            "Retrieval start | source={s} top_k={k} threshold={t:.2f}",
            s=source_id or "all",
            k=k,
            t=similarity_threshold,
        )

        # Step 1 — embed the query
        query_embedding = self._embed_query(query)

        # Step 2 — semantic search
        raw_result: RetrievalResult = self._chroma.query(
            query_embedding=query_embedding,
            query_text=query,
            source_id=source_id,
            top_k=k,
        )

        # Step 3 — filter below threshold + re-enforce top_k
        filtered = self._apply_threshold(raw_result.chunks, similarity_threshold, k)

        logger.info(
            "Retrieval complete | raw={r} filtered={f} source={s}",
            r=len(raw_result.chunks),
            f=len(filtered),
            s=source_id or "all",
        )

        return RetrievalResult(query=query, chunks=filtered, top_k=k)

    def retrieve_for_summary(
        self,
        source_id: str,
        top_k: int = 20,
        similarity_threshold: float = 0.0,
    ) -> RetrievalResult:
        """
        Retrieve a broad slice of chunks for summarization.
        Uses a broad coverage query + low threshold to maximize context breadth.

        Args:
            source_id: session_id of the source to summarize.
            top_k:     Number of chunks to include. Default 20 covers most transcripts.
            similarity_threshold: Kept at 0.0 — summaries need full coverage.

        Returns:
            RetrievalResult with chunks ordered by chunk_index (chronological).
        """
        # Generic summary query — broad enough to surface all themes
        query = "overview summary main topics key points discussed in this content"

        result = self.retrieve(
            query=query,
            source_id=source_id,
            top_k=top_k,
            similarity_threshold=similarity_threshold,
        )

        # Re-sort by chunk_index for chronological context assembly
        chronological = sorted(result.chunks, key=lambda c: c.chunk_index)
        return RetrievalResult(query=query, chunks=chronological, top_k=top_k)

    def retrieve_for_notes(
        self,
        source_id: str,
        top_k: int = 15,
    ) -> RetrievalResult:
        """
        Retrieve key-fact-dense chunks for note generation.
        Uses a targeted query to surface specific details.

        Args:
            source_id: session_id of the source.
            top_k:     Chunks to retrieve. Default 15 gives enough detail.

        Returns:
            RetrievalResult with chunks ordered by relevance score.
        """
        query = (
            "key facts definitions important points actionable steps "
            "conclusions takeaways numbers dates people mentioned"
        )
        return self.retrieve(
            query=query,
            source_id=source_id,
            top_k=top_k,
            similarity_threshold=0.15,
        )

    # ── Private helpers ───────────────────────────────────────────────────────

    def _embed_query(self, query: str):  # type: ignore[return]
        """Embed the query and wrap any error as RetrievalError."""
        try:
            return self._embedder.embed_query(query)
        except Exception as exc:
            raise RetrievalError(
                "Failed to generate query embedding.",
                detail=str(exc),
            ) from exc

    @staticmethod
    def _apply_threshold(
        chunks: list[RetrievedChunk],
        threshold: float,
        top_k: int,
    ) -> list[RetrievedChunk]:
        """
        Drop chunks below similarity_threshold and cap at top_k.
        Input is already sorted by descending score from ChromaService.
        """
        filtered = [c for c in chunks if c.score >= threshold]
        return filtered[:top_k]
