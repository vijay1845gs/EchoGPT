"""
backend/app/services/transcription_service.py
Whisper-based speech-to-text transcription service.
- Lazy singleton model loading (one load per process lifetime)
- Returns strongly-typed TranscriptionResult
- CPU-optimized defaults for 16GB RAM laptop
"""
from __future__ import annotations

import json
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import whisper

from app.config.settings import Settings, get_settings
from app.core.exceptions import TranscriptionError
from app.core.logging import logger
from app.utils.text_utils import clean_segment_text, clean_transcript


# ── Domain types ──────────────────────────────────────────────────────────────

@dataclass(frozen=True, slots=True)
class TranscriptSegment:
    """A single timestamped segment from Whisper's word-level output."""

    start: float
    end: float
    text: str


@dataclass(frozen=True, slots=True)
class TranscriptionResult:
    """
    Immutable result of a transcription run.

    Attributes:
        session_id:       Matches the IngestedMedia.session_id.
        language:         Detected language code (e.g. "en").
        raw_text:         Verbatim Whisper output — no post-processing.
        cleaned_text:     Cleaned, RAG-ready transcript.
        segments:         List of timestamped segments.
        duration_seconds: Total audio duration processed.
        model_name:       Whisper model used (e.g. "base").
        word_count:       Approximate word count of cleaned_text.
    """

    session_id: str
    language: str
    raw_text: str
    cleaned_text: str
    segments: list[TranscriptSegment]
    duration_seconds: float
    model_name: str
    word_count: int = field(default=0)

    def to_segments_dict(self) -> list[dict[str, Any]]:
        """Serialize segments to JSON-serializable list of dicts."""
        return [
            {"start": s.start, "end": s.end, "text": s.text}
            for s in self.segments
        ]


# ── Model registry (process-scoped singleton per model name) ──────────────────

class _WhisperModelRegistry:
    """
    Thread-safe registry that ensures each Whisper model variant is loaded
    at most once per process — avoids expensive repeated disk/GPU allocations.
    """

    def __init__(self) -> None:
        self._models: dict[str, Any] = {}
        self._lock = threading.Lock()

    def get(self, model_name: str, device: str) -> Any:
        """Return a cached model, loading it on first access."""
        if model_name not in self._models:
            with self._lock:
                # Double-checked locking
                if model_name not in self._models:
                    self._models[model_name] = self._load(model_name, device)
        return self._models[model_name]

    @staticmethod
    def _load(model_name: str, device: str) -> Any:
        logger.info(
            "Loading Whisper model | model={model} device={device}",
            model=model_name,
            device=device,
        )
        t0 = time.perf_counter()
        try:
            model = whisper.load_model(model_name, device=device)
        except Exception as exc:
            raise TranscriptionError(
                f"Failed to load Whisper model '{model_name}'.",
                detail=str(exc),
            ) from exc
        elapsed = time.perf_counter() - t0
        logger.info(
            "Whisper model loaded | model={model} elapsed={elapsed:.2f}s",
            model=model_name,
            elapsed=elapsed,
        )
        return model


_registry = _WhisperModelRegistry()


# ── Service ───────────────────────────────────────────────────────────────────

class TranscriptionService:
    """
    Transcribes WAV audio files using Whisper.
    Lazy-loads the configured model on first call.
    """

    # CPU-optimized transcribe options for a 16GB RAM laptop
    _TRANSCRIBE_OPTIONS: dict[str, Any] = {
        "task": "transcribe",
        "fp16": False,          # fp16 unsupported on CPU
        "verbose": False,
        "condition_on_previous_text": True,
        "compression_ratio_threshold": 2.4,
        "logprob_threshold": -1.0,
        "no_speech_threshold": 0.6,
    }

    def __init__(self, settings: Settings | None = None) -> None:
        self._settings: Settings = settings or get_settings()

    # ── Public API ────────────────────────────────────────────────────────────

    def transcribe(self, wav_path: Path, session_id: str) -> TranscriptionResult:
        """
        Transcribe a Whisper-compatible WAV file.

        Args:
            wav_path:   Path to a 16kHz mono WAV file.
            session_id: Session identifier for result correlation.

        Returns:
            TranscriptionResult with raw/cleaned text and segments.

        Raises:
            TranscriptionError: on Whisper or I/O failure.
        """
        self._assert_file(wav_path)

        # Check disk cache first to prevent redundant/duplicate Whisper calls
        cache_path = self._settings.storage_transcripts_dir / f"{session_id}.json"
        if cache_path.exists():
            logger.info("Reading cached transcript from disk | session={sid}", sid=session_id)
            try:
                with open(cache_path, "r", encoding="utf-8") as f:
                    data = json.load(f)
                
                segments = [
                    TranscriptSegment(
                        start=round(float(seg.get("start", 0.0)), 3),
                        end=round(float(seg.get("end", 0.0)), 3),
                        text=clean_segment_text(seg.get("text", "")),
                    )
                    for seg in data.get("segments", [])
                    if seg.get("text", "").strip()
                ]
                
                return TranscriptionResult(
                    session_id=data.get("session_id", session_id),
                    language=data.get("language", "unknown"),
                    raw_text=data.get("raw_text", ""),
                    cleaned_text=data.get("cleaned_text", ""),
                    segments=segments,
                    duration_seconds=data.get("duration_seconds", 0.0),
                    model_name=data.get("model_name", self._settings.whisper_model),
                    word_count=data.get("word_count", 0),
                )
            except Exception as exc:
                logger.warning(
                    "Failed to read transcript cache | session={sid} err={e}",
                    sid=session_id,
                    e=exc,
                )

        model = _registry.get(
            self._settings.whisper_model,
            self._settings.whisper_device,
        )

        options = dict(self._TRANSCRIBE_OPTIONS)
        options["language"] = self._settings.whisper_language or None  # None = auto-detect

        logger.info(
            "Transcribing | session={sid} model={m} file={f}",
            sid=session_id,
            m=self._settings.whisper_model,
            f=wav_path.name,
        )

        t0 = time.perf_counter()
        try:
            result: dict[str, Any] = model.transcribe(str(wav_path), **options)
        except Exception as exc:
            raise TranscriptionError(
                f"Whisper transcription failed for session '{session_id}'.",
                detail=str(exc),
            ) from exc

        elapsed = time.perf_counter() - t0
        logger.info(
            "Transcription complete | session={sid} elapsed={e:.2f}s lang={lang}",
            sid=session_id,
            e=elapsed,
            lang=result.get("language", "unknown"),
        )

        final_result = self._build_result(result, session_id, wav_path)

        # Cache completed result to disk
        try:
            cache_data = {
                "session_id": final_result.session_id,
                "language": final_result.language,
                "raw_text": final_result.raw_text,
                "cleaned_text": final_result.cleaned_text,
                "segments": [
                    {"start": s.start, "end": s.end, "text": s.text}
                    for s in final_result.segments
                ],
                "duration_seconds": final_result.duration_seconds,
                "model_name": final_result.model_name,
                "word_count": final_result.word_count,
            }
            self._settings.storage_transcripts_dir.mkdir(parents=True, exist_ok=True)
            with open(cache_path, "w", encoding="utf-8") as f:
                json.dump(cache_data, f, ensure_ascii=False, indent=2)
            logger.info("Cached transcript to disk | session={sid}", sid=session_id)
        except Exception as exc:
            logger.warning(
                "Failed to write transcript cache | session={sid} err={e}",
                sid=session_id,
                e=exc,
            )

        return final_result

    def warm_up(self) -> None:
        """
        Pre-load the Whisper model without transcribing anything.
        Call at application startup to avoid cold-start latency on first request.
        """
        _registry.get(self._settings.whisper_model, self._settings.whisper_device)
        logger.info(
            "Whisper model warmed up | model={m}",
            m=self._settings.whisper_model,
        )

    # ── Private helpers ───────────────────────────────────────────────────────

    def _build_result(
        self,
        whisper_output: dict[str, Any],
        session_id: str,
        wav_path: Path,
    ) -> TranscriptionResult:
        raw_text: str = whisper_output.get("text", "").strip()
        segments_raw: list[dict] = whisper_output.get("segments", [])
        language: str = whisper_output.get("language", "unknown")

        segments = [
            TranscriptSegment(
                start=round(float(seg.get("start", 0.0)), 3),
                end=round(float(seg.get("end", 0.0)), 3),
                text=clean_segment_text(seg.get("text", "")),
            )
            for seg in segments_raw
            if seg.get("text", "").strip()
        ]

        cleaned_text = clean_transcript(raw_text)
        duration = segments[-1].end if segments else 0.0

        return TranscriptionResult(
            session_id=session_id,
            language=language,
            raw_text=raw_text,
            cleaned_text=cleaned_text,
            segments=segments,
            duration_seconds=duration,
            model_name=self._settings.whisper_model,
            word_count=len(cleaned_text.split()),
        )

    @staticmethod
    def _assert_file(path: Path) -> None:
        if not path.exists():
            raise TranscriptionError(
                f"Audio file not found: {path}",
                detail={"path": str(path)},
            )
        if path.suffix.lower() != ".wav":
            raise TranscriptionError(
                f"TranscriptionService expects a .wav file, got: {path.suffix}",
                detail={"path": str(path)},
            )
        if path.stat().st_size == 0:
            raise TranscriptionError(
                f"Audio file is empty: {path.name}",
                detail={"path": str(path)},
            )
