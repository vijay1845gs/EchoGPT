"""
backend/app/api/v1/routes/media.py
Media ingestion endpoints — thin controllers, all logic in services.

Routes:
  POST /media/process-youtube  — download + normalize YouTube audio
  POST /media/upload-audio     — validate + normalize uploaded audio file
"""
from __future__ import annotations

from functools import lru_cache

from fastapi import APIRouter, Depends, UploadFile, status
from fastapi.responses import JSONResponse

from app.config.settings import Settings, get_settings
from app.core.exceptions import FileSizeLimitExceededError, UnsupportedAudioFormatError
from app.core.logging import logger
from app.schemas.media import (
    MediaUploadResponse,
    ProcessMediaResponse,
    YouTubeRequest,
)
from app.services.media_service import MediaService

router = APIRouter()


# ── Dependency ────────────────────────────────────────────────────────────────

@lru_cache(maxsize=1)
def _get_media_service() -> MediaService:
    """Singleton MediaService — avoids re-creating the service per request."""
    return MediaService()


# ── Endpoints ─────────────────────────────────────────────────────────────────

@router.post(
    "/process-youtube",
    response_model=ProcessMediaResponse,
    status_code=status.HTTP_200_OK,
    summary="Download and extract audio from a YouTube URL.",
)
async def process_youtube(
    body: YouTubeRequest,
    service: MediaService = Depends(_get_media_service),
) -> ProcessMediaResponse:
    """
    Download audio from a YouTube video and normalize it to a
    Whisper-compatible WAV file stored in the session directory.

    Returns a `source_id` that must be passed to `/transcribe`.
    """
    logger.info("POST /process-youtube | url={url}", url=body.url)

    media = service.ingest_youtube(url=body.url)

    return ProcessMediaResponse(
        source_id=media.session_id,
        title=media.title,
        source_type=media.source_type,
        duration_seconds=media.duration_seconds,
        uploader=media.metadata.get("uploader", ""),
        thumbnail=media.metadata.get("thumbnail", ""),
    )


@router.post(
    "/upload-audio",
    response_model=MediaUploadResponse,
    status_code=status.HTTP_200_OK,
    summary="Upload an audio file (mp3, wav, m4a) for transcription.",
)
async def upload_audio(
    file: UploadFile,
    settings: Settings = Depends(get_settings),
    service: MediaService = Depends(_get_media_service),
) -> MediaUploadResponse:
    """
    Accept an audio file upload, validate format + size, normalize to WAV,
    and persist it for downstream transcription.

    Supported formats: mp3, wav, m4a, ogg, flac.
    Returns a `source_id` that must be passed to `/transcribe`.
    """
    filename = file.filename or "upload"
    logger.info("POST /upload-audio | filename={f}", f=filename)

    # Read entire file into memory — validated against size limit in service
    file_bytes = await file.read()

    media = service.ingest_upload(
        file_bytes=file_bytes,
        original_filename=filename,
    )

    return MediaUploadResponse(
        source_id=media.session_id,
        original_filename=media.original_filename,
        source_type=media.source_type,
        duration_seconds=media.duration_seconds,
        file_size_kb=round(len(file_bytes) / 1024, 2),
    )
