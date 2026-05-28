"""
backend/app/models/document.py
Internal domain models for the RAG pipeline.
No ORM. No DB abstraction. Pure typed domain objects.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


# ── Source document ───────────────────────────────────────────────────────────

@dataclass(frozen=True, slots=True)
class SourceDocument:
    """
    Represents a fully ingested and indexed media source.
    Created after transcription + chunking + embedding + ChromaDB upsert.

    Attributes:
        source_id:        session_id — primary key across the entire pipeline.
        title:            Human-readable title (YouTube title or filename).
        source_type:      "youtube" | "upload"
        duration_seconds: Total audio duration in seconds.
        language:         Detected language code (e.g. "en").
        chunk_count:      Number of TextChunks indexed for this source.
        word_count:       Total word count of cleaned transcript.
        collection_name:  ChromaDB collection this source lives in.
        metadata:         Arbitrary extra metadata (uploader, thumbnail, etc.).
    """

    source_id: str
    title: str
    source_type: str
    duration_seconds: float
    language: str
    chunk_count: int
    word_count: int
    collection_name: str
    metadata: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "source_id": self.source_id,
            "title": self.title,
            "source_type": self.source_type,
            "duration_seconds": self.duration_seconds,
            "language": self.language,
            "chunk_count": self.chunk_count,
            "word_count": self.word_count,
            "collection_name": self.collection_name,
            **self.metadata,
        }


# ── Retrieved chunk ───────────────────────────────────────────────────────────

@dataclass(frozen=True, slots=True)
class RetrievedChunk:
    """
    A single chunk returned from a ChromaDB similarity search.

    Attributes:
        chunk_id:     Deterministic chunk identifier.
        source_id:    session_id of the originating media.
        text:         The chunk's cleaned text content.
        start_time:   Start timestamp in seconds within the source audio.
        end_time:     End timestamp in seconds within the source audio.
        chunk_index:  Zero-based position in the ordered chunk list.
        score:        Cosine similarity score in [0.0, 1.0]. Higher = more relevant.
    """

    chunk_id: str
    source_id: str
    text: str
    start_time: float
    end_time: float
    chunk_index: int
    score: float

    def to_dict(self) -> dict[str, Any]:
        return {
            "chunk_id": self.chunk_id,
            "source_id": self.source_id,
            "text": self.text,
            "start_time": self.start_time,
            "end_time": self.end_time,
            "chunk_index": self.chunk_index,
            "score": round(self.score, 4),
        }

    @property
    def timestamp_label(self) -> str:
        """Human-readable timestamp range, e.g. '00:15 – 00:38'."""
        return f"{_fmt_seconds(self.start_time)} – {_fmt_seconds(self.end_time)}"


# ── Retrieval result ──────────────────────────────────────────────────────────

@dataclass(frozen=True, slots=True)
class RetrievalResult:
    """
    Aggregated result from a single semantic search query.

    Attributes:
        query:   The original user query string.
        chunks:  Ordered list of RetrievedChunk (highest score first).
        top_k:   The requested top-k value used for retrieval.
    """

    query: str
    chunks: list[RetrievedChunk]
    top_k: int

    @property
    def context_text(self) -> str:
        """
        Concatenated chunk texts for LLM context injection.
        Chunks are separated by a blank line for readability.
        """
        return "\n\n".join(c.text for c in self.chunks)

    @property
    def has_results(self) -> bool:
        return len(self.chunks) > 0

    def to_dict(self) -> dict[str, Any]:
        return {
            "query": self.query,
            "top_k": self.top_k,
            "result_count": len(self.chunks),
            "chunks": [c.to_dict() for c in self.chunks],
        }


# ── Private helpers ───────────────────────────────────────────────────────────

def _fmt_seconds(seconds: float) -> str:
    """Format seconds as MM:SS string."""
    total = int(max(0.0, seconds))
    m, s = divmod(total, 60)
    return f"{m:02d}:{s:02d}"
