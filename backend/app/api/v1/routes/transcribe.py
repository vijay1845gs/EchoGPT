"""
backend/app/api/v1/routes/transcribe.py
Transcription endpoints — thin controllers.

Routes:
  POST /transcribe          — transcribe + auto-index a previously ingested source
  POST /transcribe/search   — keyword search within a transcript
"""
from __future__ import annotations

import time
from functools import lru_cache
from pathlib import Path

from fastapi import APIRouter, Depends, status

from app.config.settings import Settings, get_settings
from app.core.exceptions import TranscriptNotFoundError
from app.core.logging import logger
from app.schemas.transcript import (
    TimestampedSegment,
    TranscribeRequest,
    TranscriptResponse,
    TranscriptSearchRequest,
    TranscriptSearchResponse,
    TranscriptSearchResult,
)
from app.services.transcription_service import TranscriptionService
from app.rag.pipeline import RAGPipeline

router = APIRouter()


# ── Dependencies ──────────────────────────────────────────────────────────────

@lru_cache(maxsize=1)
def _get_transcription_service() -> TranscriptionService:
    """Singleton TranscriptionService — model loaded once per process."""
    return TranscriptionService()


@lru_cache(maxsize=1)
def _get_pipeline() -> RAGPipeline:
    """Singleton RAGPipeline — shares embedding + chroma services."""
    return RAGPipeline()


# ── Endpoints ─────────────────────────────────────────────────────────────────

@router.post(
    "",
    response_model=TranscriptResponse,
    status_code=status.HTTP_200_OK,
    summary="Transcribe a previously ingested audio source using Whisper.",
)
async def transcribe(
    body: TranscribeRequest,
    settings: Settings = Depends(get_settings),
    service: TranscriptionService = Depends(_get_transcription_service),
    pipeline: RAGPipeline = Depends(_get_pipeline),
) -> TranscriptResponse:
    """
    Transcribe the normalized WAV file associated with `source_id`,
    then auto-index the chunks into ChromaDB so the source is
    immediately queryable via /ask, /summary, and /notes.

    The `source_id` is returned by `/media/process-youtube` or
    `/media/upload-audio`. Transcription uses the Whisper model
    configured in settings (default: `base`).
    """
    logger.info("POST /transcribe | source_id={s}", s=body.source_id)

    wav_path = _resolve_wav(body.source_id, settings)

    t0 = time.perf_counter()
    result = service.transcribe(wav_path=wav_path, session_id=body.source_id)
    proc_ms = round((time.perf_counter() - t0) * 1000, 2)

    # Auto-index into ChromaDB — makes source queryable immediately
    try:
        chunk_count = pipeline.index_transcript(
            source_id=body.source_id,
            transcription_service=service,
            segments=result.segments,
        )
        logger.info(
            "Auto-indexed transcript | source={s} chunks={c}",
            s=body.source_id,
            c=chunk_count,
        )
    except Exception as exc:  # noqa: BLE001
        # Indexing failure must not block the transcription response
        logger.warning(
            "Auto-indexing failed | source={s} err={e}",
            s=body.source_id,
            e=exc,
        )

    segments = [
        TimestampedSegment(start=seg.start, end=seg.end, text=seg.text)
        for seg in result.segments
    ]

    return TranscriptResponse(
        source_id=result.session_id,
        language=result.language,
        raw_transcript=result.raw_text,
        cleaned_transcript=result.cleaned_text,
        segments=segments,
        duration_seconds=result.duration_seconds,
        word_count=result.word_count,
        model_used=result.model_name,
        processing_time_ms=proc_ms,
    )


@router.post(
    "/search",
    response_model=TranscriptSearchResponse,
    status_code=status.HTTP_200_OK,
    summary="Keyword search within a transcript's timestamped segments.",
)
async def search_transcript(
    body: TranscriptSearchRequest,
    settings: Settings = Depends(get_settings),
    service: TranscriptionService = Depends(_get_transcription_service),
) -> TranscriptSearchResponse:
    """
    Search for a keyword or phrase within the timestamped segments of a
    previously transcribed source. Returns matching segments with context.
    """
    logger.info(
        "POST /transcribe/search | source_id={s} query={q}",
        s=body.source_id,
        q=body.query,
    )

    wav_path = _resolve_wav(body.source_id, settings)
    result = service.transcribe(wav_path=wav_path, session_id=body.source_id)

    query_lower = body.query.lower()
    matches: list[TranscriptSearchResult] = []

    for idx, seg in enumerate(result.segments):
        if query_lower in seg.text.lower():
            # Build a context snippet: 40 chars before + match + 40 chars after
            pos = seg.text.lower().find(query_lower)
            snippet_start = max(0, pos - 40)
            snippet_end = min(len(seg.text), pos + len(body.query) + 40)
            snippet = seg.text[snippet_start:snippet_end].strip()
            if snippet_start > 0:
                snippet = f"…{snippet}"
            if snippet_end < len(seg.text):
                snippet = f"{snippet}…"

            matches.append(
                TranscriptSearchResult(
                    segment_index=idx,
                    start=seg.start,
                    end=seg.end,
                    text=seg.text,
                    match_snippet=snippet,
                )
            )

    return TranscriptSearchResponse(
        source_id=body.source_id,
        query=body.query,
        results=matches,
        total_matches=len(matches),
    )


# ── Private helpers ───────────────────────────────────────────────────────────

def _resolve_wav(source_id: str, settings: Settings) -> Path:
    """
    Resolve the WAV file path for a source_id.
    Raises TranscriptNotFoundError if the file does not exist.
    """
    wav_path = settings.storage_audio_dir / f"{source_id}.wav"
    if not wav_path.exists():
        raise TranscriptNotFoundError(
            f"No audio file found for source_id '{source_id}'. "
            "Ensure the media was successfully ingested first.",
            detail={"source_id": source_id, "expected_path": str(wav_path)},
        )
    return wav_path
