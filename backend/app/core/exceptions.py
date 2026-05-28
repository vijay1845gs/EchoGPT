"""
backend/app/core/exceptions.py
Custom exception hierarchy + FastAPI exception handlers.
"""
from __future__ import annotations

from typing import Any

from fastapi import FastAPI, Request, status
from fastapi.responses import JSONResponse

from app.core.logging import logger


# ── Base ──────────────────────────────────────────────────────────────────────

class WhisperAIError(Exception):
    """Root exception for all application-level errors."""

    status_code: int = status.HTTP_500_INTERNAL_SERVER_ERROR
    error_code: str = "INTERNAL_ERROR"

    def __init__(self, message: str, detail: Any = None) -> None:
        self.message = message
        self.detail = detail
        super().__init__(message)


# ── Media ─────────────────────────────────────────────────────────────────────

class MediaDownloadError(WhisperAIError):
    status_code = status.HTTP_422_UNPROCESSABLE_ENTITY
    error_code = "MEDIA_DOWNLOAD_FAILED"


class InvalidMediaURLError(WhisperAIError):
    status_code = status.HTTP_400_BAD_REQUEST
    error_code = "INVALID_MEDIA_URL"


class UnsupportedAudioFormatError(WhisperAIError):
    status_code = status.HTTP_415_UNSUPPORTED_MEDIA_TYPE
    error_code = "UNSUPPORTED_AUDIO_FORMAT"


class FileSizeLimitExceededError(WhisperAIError):
    status_code = status.HTTP_413_REQUEST_ENTITY_TOO_LARGE
    error_code = "FILE_SIZE_LIMIT_EXCEEDED"


# ── Transcription ─────────────────────────────────────────────────────────────

class TranscriptionError(WhisperAIError):
    status_code = status.HTTP_500_INTERNAL_SERVER_ERROR
    error_code = "TRANSCRIPTION_FAILED"


class TranscriptNotFoundError(WhisperAIError):
    status_code = status.HTTP_404_NOT_FOUND
    error_code = "TRANSCRIPT_NOT_FOUND"


# ── RAG / Embeddings ──────────────────────────────────────────────────────────

class EmbeddingError(WhisperAIError):
    status_code = status.HTTP_500_INTERNAL_SERVER_ERROR
    error_code = "EMBEDDING_FAILED"


class ChromaDBError(WhisperAIError):
    status_code = status.HTTP_500_INTERNAL_SERVER_ERROR
    error_code = "VECTORSTORE_ERROR"


class RetrievalError(WhisperAIError):
    status_code = status.HTTP_500_INTERNAL_SERVER_ERROR
    error_code = "RETRIEVAL_FAILED"


# ── LLM ───────────────────────────────────────────────────────────────────────

class LLMConnectionError(WhisperAIError):
    status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    error_code = "LLM_UNAVAILABLE"


class LLMTimeoutError(WhisperAIError):
    status_code = status.HTTP_504_GATEWAY_TIMEOUT
    error_code = "LLM_TIMEOUT"


class LLMResponseError(WhisperAIError):
    status_code = status.HTTP_502_BAD_GATEWAY
    error_code = "LLM_RESPONSE_ERROR"


# ── Validation ────────────────────────────────────────────────────────────────

class ValidationError(WhisperAIError):
    status_code = status.HTTP_422_UNPROCESSABLE_ENTITY
    error_code = "VALIDATION_ERROR"


# ── Handlers ──────────────────────────────────────────────────────────────────

def _error_response(exc: WhisperAIError) -> JSONResponse:
    payload: dict[str, Any] = {
        "error": {
            "code": exc.error_code,
            "message": exc.message,
        }
    }
    if exc.detail is not None:
        payload["error"]["detail"] = exc.detail
    return JSONResponse(status_code=exc.status_code, content=payload)


def register_exception_handlers(app: FastAPI) -> None:
    """Attach all exception handlers to the FastAPI application."""

    @app.exception_handler(WhisperAIError)
    async def whisperai_error_handler(
        request: Request, exc: WhisperAIError
    ) -> JSONResponse:
        logger.warning(
            "Application error | code={code} path={path} message={msg}",
            code=exc.error_code,
            path=request.url.path,
            msg=exc.message,
        )
        return _error_response(exc)

    @app.exception_handler(Exception)
    async def unhandled_error_handler(
        request: Request, exc: Exception
    ) -> JSONResponse:
        logger.exception(
            "Unhandled exception | path={path}",
            path=request.url.path,
        )
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content={
                "error": {
                    "code": "INTERNAL_ERROR",
                    "message": "An unexpected error occurred.",
                }
            },
        )
