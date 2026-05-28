"""
backend/app/rag/pipeline.py
End-to-end RAG pipeline orchestrator.
Thin coordination layer — no business logic lives here.
Wires: EmbeddingService → ChromaService → Retriever → LLMService.
"""
from __future__ import annotations

import time

from app.config.settings import Settings, get_settings
from app.core.exceptions import ChromaDBError, RetrievalError, TranscriptNotFoundError
from app.core.logging import logger
from app.rag.retriever import Retriever
from app.schemas.generation import AskResponse, NotesResponse, SummaryResponse
from app.services.chroma_service import ChromaService
from app.services.embedding_service import EmbeddingService
from app.services.llm_service import LLMService
from app.services.transcription_service import TranscriptionService


class RAGPipeline:
    """
    Orchestrates the complete RAG flow for question answering,
    summarization, and note generation.

    Services are injected for testability. When constructed without
    arguments all services are instantiated with shared settings,
    picking up their own lazy singleton model registries.
    """

    def __init__(
        self,
        settings: Settings | None = None,
        embedding_service: EmbeddingService | None = None,
        chroma_service: ChromaService | None = None,
        llm_service: LLMService | None = None,
    ) -> None:
        self._settings = settings or get_settings()
        self._embedder = embedding_service or EmbeddingService(self._settings)
        self._chroma = chroma_service or ChromaService(self._settings)
        self._llm = llm_service or LLMService(self._settings)
        self._retriever = Retriever(
            embedding_service=self._embedder,
            chroma_service=self._chroma,
            settings=self._settings,
        )

    # ── Public API ────────────────────────────────────────────────────────────

    def ask(
        self,
        source_id: str,
        query: str,
        top_k: int | None = None,
        similarity_threshold: float = 0.30,
    ) -> AskResponse:
        """
        Answer a natural language question from transcript context.

        Flow:
          embed query → retrieve top-k chunks → build QA prompt → LLM answer

        Args:
            source_id:            Restrict retrieval to this session.
            query:                User's question.
            top_k:                Override default retrieval count.
            similarity_threshold: Minimum relevance score for chunks.

        Returns:
            AskResponse with grounded answer and source citations.
        """
        logger.info(
            "Pipeline.ask | source={s} query_len={q}",
            s=source_id,
            q=len(query),
        )
        t0 = time.perf_counter()

        self._assert_source_indexed(source_id)

        retrieval = self._retriever.retrieve(
            query=query,
            source_id=source_id,
            top_k=top_k,
            similarity_threshold=similarity_threshold,
        )

        response = self._llm.generate_answer(
            query=query,
            retriever=self._retriever,
            source_id=source_id,
        )

        logger.info(
            "Pipeline.ask done | source={s} elapsed={e:.0f}ms",
            s=source_id,
            e=(time.perf_counter() - t0) * 1000,
        )
        return response

    def summarize(
        self,
        source_id: str,
        title: str = "",
        top_k: int = 20,
    ) -> SummaryResponse:
        """
        Generate a structured summary of a transcript.

        Flow:
          retrieve broad coverage chunks → build summary prompt → LLM summary

        Args:
            source_id: Session ID of the source.
            title:     Optional title for LLM context.
            top_k:     Number of chunks for context breadth.

        Returns:
            SummaryResponse with overview, key points and conclusion.
        """
        logger.info("Pipeline.summarize | source={s}", s=source_id)
        t0 = time.perf_counter()

        self._assert_source_indexed(source_id)

        # Override retriever's default top_k for summaries
        retriever_with_k = Retriever(
            embedding_service=self._embedder,
            chroma_service=self._chroma,
            settings=self._settings,
        )

        response = self._llm.generate_summary(
            source_id=source_id,
            retriever=retriever_with_k,
            title=title,
        )

        logger.info(
            "Pipeline.summarize done | source={s} words={w} elapsed={e:.0f}ms",
            s=source_id,
            w=response.word_count,
            e=(time.perf_counter() - t0) * 1000,
        )
        return response

    def generate_notes(
        self,
        source_id: str,
        title: str = "",
        top_k: int = 15,
    ) -> NotesResponse:
        """
        Generate structured bullet-point notes from a transcript.

        Flow:
          retrieve key-fact chunks → build notes prompt → LLM notes

        Args:
            source_id: Session ID of the source.
            title:     Optional title for LLM context.
            top_k:     Number of key-fact-dense chunks to retrieve.

        Returns:
            NotesResponse with Markdown-formatted notes.
        """
        logger.info("Pipeline.generate_notes | source={s}", s=source_id)
        t0 = time.perf_counter()

        self._assert_source_indexed(source_id)

        response = self._llm.generate_notes(
            source_id=source_id,
            retriever=self._retriever,
            title=title,
        )

        logger.info(
            "Pipeline.generate_notes done | source={s} elapsed={e:.0f}ms",
            s=source_id,
            e=(time.perf_counter() - t0) * 1000,
        )
        return response

    def index_transcript(
        self,
        source_id: str,
        transcription_service: TranscriptionService,
        segments: list | None = None,
    ) -> int:
        """
        Full indexing pipeline: transcribe → chunk → embed → upsert ChromaDB.
        Called internally after transcription to make the source queryable.

        Args:
            source_id:             Session ID.
            transcription_service: Shared transcription service instance.
            segments:              Pre-transcribed segments (optional, skips transcription).

        Returns:
            Number of chunks indexed.
        """
        from app.rag.chunker import TranscriptChunker
        from app.services.chroma_service import ChromaService

        settings = self._settings
        wav_path = settings.storage_audio_dir / f"{source_id}.wav"

        logger.info("Pipeline.index_transcript | source={s}", s=source_id)
        t0 = time.perf_counter()

        # 1 — Transcribe (only if not pre-transcribed)
        if segments is None:
            result = transcription_service.transcribe(
                wav_path=wav_path,
                session_id=source_id,
            )
            segments = result.segments

        # 2 — Chunk
        chunker = TranscriptChunker(settings=settings)
        chunks = chunker.chunk(segments=segments, source_id=source_id)

        if not chunks:
            logger.warning(
                "No chunks produced for source={s} — transcript may be too short.",
                s=source_id,
            )
            return 0

        # 3 — Embed
        embedded = self._embedder.embed_chunks(chunks)

        # 4 — Upsert
        count = self._chroma.upsert_chunks(embedded)

        logger.info(
            "Indexing complete | source={s} chunks={c} elapsed={e:.0f}ms",
            s=source_id,
            c=count,
            e=(time.perf_counter() - t0) * 1000,
        )
        return count

    # ── Private helpers ───────────────────────────────────────────────────────

    def _assert_source_indexed(self, source_id: str) -> None:
        """
        Verify the source has indexed chunks in ChromaDB.
        Raises TranscriptNotFoundError if not found.
        """
        if not self._chroma.source_exists(source_id):
            raise TranscriptNotFoundError(
                f"No indexed transcript found for source_id '{source_id}'. "
                "Ensure the source has been transcribed and indexed first.",
                detail={"source_id": source_id},
            )
