"""
backend/app/services/chroma_service.py
ChromaDB persistent vector store service.
- PersistentClient only (no in-memory, no HTTP client)
- Cosine similarity via L2-normalized embeddings
- Upsert idempotent — safe to re-index without duplicates
- Metadata filtering support for multi-source collections
"""
from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Any

import chromadb
import numpy as np
from chromadb import PersistentClient
from chromadb.api.models.Collection import Collection

from app.config.settings import Settings, get_settings
from app.core.exceptions import ChromaDBError, RetrievalError
from app.core.logging import logger
from app.models.document import RetrievedChunk, RetrievalResult
from app.services.embedding_service import EmbeddedChunk


# ── Status type ───────────────────────────────────────────────────────────────

@dataclass(frozen=True, slots=True)
class ChromaServiceStatus:
    persist_dir: str
    collection_name: str
    document_count: int
    is_healthy: bool


# ── Service ───────────────────────────────────────────────────────────────────

class ChromaService:
    """
    Abstraction over ChromaDB for the WhisperAI RAG pipeline.

    Lifecycle:
      - __init__ creates the PersistentClient and collection on first call.
      - All mutations are idempotent (upsert, not insert).
      - Collection is shared across sources; source_id in metadata
        allows per-source filtering and deletion.
    """

    def __init__(self, settings: Settings | None = None) -> None:
        self._settings: Settings = settings or get_settings()
        self._client: PersistentClient | None = None
        self._collection: Collection | None = None

    # ── Public API ────────────────────────────────────────────────────────────

    def upsert_chunks(self, embedded_chunks: list[EmbeddedChunk]) -> int:
        """
        Upsert a batch of EmbeddedChunks into ChromaDB.
        Idempotent — existing chunk_ids are overwritten with fresh data.

        Args:
            embedded_chunks: Output of EmbeddingService.embed_chunks().

        Returns:
            Number of chunks upserted.

        Raises:
            ChromaDBError: on ChromaDB client failure.
        """
        if not embedded_chunks:
            logger.warning("upsert_chunks called with empty list")
            return 0

        collection = self._get_collection()

        ids: list[str] = []
        embeddings: list[list[float]] = []
        documents: list[str] = []
        metadatas: list[dict[str, Any]] = []

        for ec in embedded_chunks:
            ids.append(ec.chunk.chunk_id)
            embeddings.append(ec.embedding.tolist())
            documents.append(ec.chunk.text)
            metadatas.append({
                "chunk_id": ec.chunk.chunk_id,
                "source_id": ec.chunk.source_id,
                "start_time": ec.chunk.start_time,
                "end_time": ec.chunk.end_time,
                "chunk_index": ec.chunk.chunk_index,
                "word_count": ec.chunk.word_count,
                "embedding_model": ec.model,
            })

        source_id = embedded_chunks[0].chunk.source_id
        logger.info(
            "Upserting chunks | source={s} count={n} collection={c}",
            s=source_id,
            n=len(ids),
            c=self._collection_name,
        )

        t0 = time.perf_counter()
        try:
            collection.upsert(
                ids=ids,
                embeddings=embeddings,
                documents=documents,
                metadatas=metadatas,
            )
        except Exception as exc:
            raise ChromaDBError(
                f"Failed to upsert {len(ids)} chunks for source '{source_id}'.",
                detail=str(exc),
            ) from exc

        elapsed = time.perf_counter() - t0
        logger.info(
            "Upsert complete | source={s} count={n} elapsed={e:.2f}s",
            s=source_id,
            n=len(ids),
            e=elapsed,
        )
        return len(ids)

    def query(
        self,
        query_embedding: np.ndarray,
        query_text: str,
        source_id: str | None = None,
        top_k: int | None = None,
    ) -> RetrievalResult:
        """
        Perform cosine similarity search against the collection.

        Args:
            query_embedding: L2-normalized float32 array from EmbeddingService.embed_query().
            query_text:      Original query string (stored in RetrievalResult).
            source_id:       If provided, restrict results to this source only.
            top_k:           Number of results to return. Defaults to settings value.

        Returns:
            RetrievalResult with ordered RetrievedChunk list (highest score first).

        Raises:
            RetrievalError: on ChromaDB query failure.
        """
        k = top_k or self._settings.retrieval_top_k
        collection = self._get_collection()

        where_filter: dict[str, Any] | None = (
            {"source_id": {"$eq": source_id}} if source_id else None
        )

        logger.info(
            "Querying ChromaDB | source={s} top_k={k} collection={c}",
            s=source_id or "all",
            k=k,
            c=self._collection_name,
        )

        t0 = time.perf_counter()
        try:
            results = collection.query(
                query_embeddings=[query_embedding.tolist()],
                n_results=k,
                where=where_filter,
                include=["documents", "metadatas", "distances"],
            )
        except Exception as exc:
            raise RetrievalError(
                "ChromaDB similarity search failed.",
                detail=str(exc),
            ) from exc

        elapsed = time.perf_counter() - t0

        chunks = self._parse_query_results(results)

        logger.info(
            "Query complete | returned={n} elapsed={e:.3f}s",
            n=len(chunks),
            e=elapsed,
        )

        return RetrievalResult(query=query_text, chunks=chunks, top_k=k)

    def delete_source(self, source_id: str) -> int:
        """
        Delete all chunks belonging to a source from the collection.

        Args:
            source_id: session_id to purge.

        Returns:
            Number of chunks deleted.

        Raises:
            ChromaDBError: on deletion failure.
        """
        collection = self._get_collection()

        try:
            # Fetch IDs first — ChromaDB delete requires explicit IDs
            existing = collection.get(
                where={"source_id": {"$eq": source_id}},
                include=[],
            )
            ids_to_delete: list[str] = existing.get("ids", [])

            if not ids_to_delete:
                logger.info("No chunks found to delete | source={s}", s=source_id)
                return 0

            collection.delete(ids=ids_to_delete)
            logger.info(
                "Deleted chunks | source={s} count={n}",
                s=source_id,
                n=len(ids_to_delete),
            )
            return len(ids_to_delete)
        except Exception as exc:
            raise ChromaDBError(
                f"Failed to delete chunks for source '{source_id}'.",
                detail=str(exc),
            ) from exc

    def source_exists(self, source_id: str) -> bool:
        """Return True if the collection contains any chunks for source_id."""
        try:
            collection = self._get_collection()
            result = collection.get(
                where={"source_id": {"$eq": source_id}},
                include=[],
                limit=1,
            )
            return len(result.get("ids", [])) > 0
        except Exception:  # noqa: BLE001
            return False

    def status(self) -> ChromaServiceStatus:
        """Return a health snapshot of the ChromaDB service."""
        try:
            collection = self._get_collection()
            count = collection.count()
            return ChromaServiceStatus(
                persist_dir=str(self._settings.chroma_persist_dir),
                collection_name=self._collection_name,
                document_count=count,
                is_healthy=True,
            )
        except Exception as exc:  # noqa: BLE001
            logger.warning("ChromaDB health check failed | err={e}", e=exc)
            return ChromaServiceStatus(
                persist_dir=str(self._settings.chroma_persist_dir),
                collection_name=self._collection_name,
                document_count=0,
                is_healthy=False,
            )

    # ── Private helpers ───────────────────────────────────────────────────────

    @property
    def _collection_name(self) -> str:
        return f"{self._settings.chroma_collection_prefix}_transcripts"

    def _get_client(self) -> PersistentClient:
        if self._client is None:
            persist_dir = str(self._settings.chroma_persist_dir.resolve())
            logger.info(
                "Initializing ChromaDB PersistentClient | path={p}",
                p=persist_dir,
            )
            try:
                self._client = chromadb.PersistentClient(path=persist_dir)
            except Exception as exc:
                raise ChromaDBError(
                    "Failed to initialize ChromaDB PersistentClient.",
                    detail=str(exc),
                ) from exc
        return self._client

    def _get_collection(self) -> Collection:
        if self._collection is None:
            client = self._get_client()
            try:
                # get_or_create is idempotent — safe on every startup
                self._collection = client.get_or_create_collection(
                    name=self._collection_name,
                    metadata={
                        # cosine distance on L2-normalized vectors
                        # is equivalent to cosine similarity
                        "hnsw:space": "cosine",
                    },
                )
                logger.info(
                    "ChromaDB collection ready | name={n} count={c}",
                    n=self._collection_name,
                    c=self._collection.count(),
                )
            except Exception as exc:
                raise ChromaDBError(
                    f"Failed to get/create ChromaDB collection '{self._collection_name}'.",
                    detail=str(exc),
                ) from exc
        return self._collection

    @staticmethod
    def _parse_query_results(raw: dict[str, Any]) -> list[RetrievedChunk]:
        """
        Parse raw ChromaDB query output into RetrievedChunk objects.

        ChromaDB returns lists-of-lists (one inner list per query embedding).
        We always query with a single embedding so index [0] is safe.

        Distances from cosine space are in [0, 2] where 0 = identical.
        Convert to similarity score: score = 1 - (distance / 2) → [0, 1].
        """
        ids: list[str] = (raw.get("ids") or [[]])[0]
        documents: list[str] = (raw.get("documents") or [[]])[0]
        metadatas: list[dict] = (raw.get("metadatas") or [[]])[0]
        distances: list[float] = (raw.get("distances") or [[]])[0]

        chunks: list[RetrievedChunk] = []
        for doc_id, text, meta, dist in zip(ids, documents, metadatas, distances):
            score = round(1.0 - (dist / 2.0), 4)
            chunks.append(
                RetrievedChunk(
                    chunk_id=meta.get("chunk_id", doc_id),
                    source_id=meta.get("source_id", ""),
                    text=text,
                    start_time=float(meta.get("start_time", 0.0)),
                    end_time=float(meta.get("end_time", 0.0)),
                    chunk_index=int(meta.get("chunk_index", 0)),
                    score=score,
                )
            )

        # Highest similarity first
        chunks.sort(key=lambda c: c.score, reverse=True)
        return chunks
