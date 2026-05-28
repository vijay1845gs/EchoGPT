"""
backend/app/rag/chunker.py
Timestamp-aware sliding window chunker for Whisper transcript segments.
Produces stable, deterministic, RAG-ready TextChunk objects.
"""
from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from typing import Sequence

from app.config.settings import Settings, get_settings
from app.core.logging import logger
from app.services.transcription_service import TranscriptSegment


# ── Domain type ───────────────────────────────────────────────────────────────

@dataclass(frozen=True, slots=True)
class TextChunk:
    """
    Immutable RAG-ready text chunk derived from transcript segments.

    Attributes:
        chunk_id:    Deterministic SHA-256-based UUID (hex[:32]) — stable
                     across re-runs for the same source content.
        text:        Cleaned chunk text.
        source_id:   session_id of the originating media.
        start_time:  Start timestamp (seconds) of the first segment in chunk.
        end_time:    End timestamp (seconds) of the last segment in chunk.
        chunk_index: Zero-based position in the ordered chunk list.
        word_count:  Approximate word count of text.
    """

    chunk_id: str
    text: str
    source_id: str
    start_time: float
    end_time: float
    chunk_index: int
    word_count: int = field(default=0)

    def to_dict(self) -> dict:
        """Serialize to JSON-compatible dict (for ChromaDB metadata)."""
        return {
            "chunk_id": self.chunk_id,
            "text": self.text,
            "source_id": self.source_id,
            "start_time": self.start_time,
            "end_time": self.end_time,
            "chunk_index": self.chunk_index,
            "word_count": self.word_count,
        }


# ── Chunker ───────────────────────────────────────────────────────────────────

class TranscriptChunker:
    """
    Converts a list of TranscriptSegments into overlapping TextChunks.

    Strategy:
      - Operates on word-count boundaries (not character count) for more
        semantically consistent chunks from spoken language.
      - Builds chunks by accumulating segments until word budget is exhausted.
      - Overlap is achieved by back-tracking `overlap` words into the
        previous chunk before starting the next one.
      - Each chunk's timestamps are derived from the segments it contains.
    """

    def __init__(self, settings: Settings | None = None) -> None:
        self._settings: Settings = settings or get_settings()
        self._chunk_size: int = self._settings.chunk_size       # words
        self._overlap: int = self._settings.chunk_overlap       # words

    # ── Public API ────────────────────────────────────────────────────────────

    def chunk(
        self,
        segments: Sequence[TranscriptSegment],
        source_id: str,
    ) -> list[TextChunk]:
        """
        Chunk a sequence of transcript segments into overlapping TextChunks.

        Args:
            segments:  Ordered list of TranscriptSegment from Whisper.
            source_id: session_id — embedded into every chunk for retrieval.

        Returns:
            Ordered list of TextChunk objects. Empty list if no segments.
        """
        if not segments:
            logger.warning("Chunker received empty segments | source={s}", s=source_id)
            return []

        # Flatten segments into word-level tokens preserving segment boundaries
        word_tokens = self._tokenize_segments(segments)

        if not word_tokens:
            return []

        chunks: list[TextChunk] = []
        cursor: int = 0
        chunk_index: int = 0
        total_words = len(word_tokens)

        while cursor < total_words:
            end = min(cursor + self._chunk_size, total_words)
            window = word_tokens[cursor:end]

            text = self._tokens_to_text(window)
            start_time = window[0]["start"]
            end_time = window[-1]["end"]
            word_count = len(window)

            chunk = TextChunk(
                chunk_id=self._make_chunk_id(source_id, chunk_index, text),
                text=text,
                source_id=source_id,
                start_time=round(start_time, 3),
                end_time=round(end_time, 3),
                chunk_index=chunk_index,
                word_count=word_count,
            )
            chunks.append(chunk)

            # Advance cursor: full window minus overlap
            advance = max(1, self._chunk_size - self._overlap)
            cursor += advance
            chunk_index += 1

        logger.info(
            "Chunking complete | source={s} segments={seg} chunks={c} "
            "chunk_size={cs} overlap={ov}",
            s=source_id,
            seg=len(segments),
            c=len(chunks),
            cs=self._chunk_size,
            ov=self._overlap,
        )
        return chunks

    def chunk_plain_text(
        self,
        text: str,
        source_id: str,
    ) -> list[TextChunk]:
        """
        Chunk a raw text string (no timestamps) into TextChunks.
        Timestamps default to 0.0.
        Useful for re-chunking cleaned transcripts without segment data.
        """
        words = text.split()
        if not words:
            return []

        chunks: list[TextChunk] = []
        cursor = 0
        chunk_index = 0
        total = len(words)

        while cursor < total:
            end = min(cursor + self._chunk_size, total)
            window_words = words[cursor:end]
            text_chunk = " ".join(window_words)

            chunks.append(TextChunk(
                chunk_id=self._make_chunk_id(source_id, chunk_index, text_chunk),
                text=text_chunk,
                source_id=source_id,
                start_time=0.0,
                end_time=0.0,
                chunk_index=chunk_index,
                word_count=len(window_words),
            ))

            advance = max(1, self._chunk_size - self._overlap)
            cursor += advance
            chunk_index += 1

        return chunks

    # ── Private helpers ───────────────────────────────────────────────────────

    @staticmethod
    def _tokenize_segments(
        segments: Sequence[TranscriptSegment],
    ) -> list[dict]:
        """
        Expand each segment into per-word tokens, distributing the segment's
        time range evenly across its words so each token carries a timestamp.

        Returns:
            List of dicts: {"word": str, "start": float, "end": float}
        """
        tokens: list[dict] = []
        for seg in segments:
            words = seg.text.split()
            if not words:
                continue
            seg_duration = max(0.0, seg.end - seg.start)
            per_word = seg_duration / len(words) if len(words) > 1 else seg_duration

            for i, word in enumerate(words):
                tokens.append({
                    "word": word,
                    "start": seg.start + i * per_word,
                    "end": seg.start + (i + 1) * per_word,
                })
        return tokens

    @staticmethod
    def _tokens_to_text(tokens: list[dict]) -> str:
        return " ".join(t["word"] for t in tokens).strip()

    @staticmethod
    def _make_chunk_id(source_id: str, chunk_index: int, text: str) -> str:
        """
        Deterministic chunk ID derived from source + index + content.
        Stable across re-runs — same input always yields the same ID.
        """
        raw = f"{source_id}:{chunk_index}:{text[:64]}"
        return hashlib.sha256(raw.encode()).hexdigest()[:32]
