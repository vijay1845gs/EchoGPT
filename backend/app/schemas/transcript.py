"""
backend/app/schemas/transcript.py
Pydantic schemas for transcription request/response contracts.
"""
from __future__ import annotations

from pydantic import BaseModel, Field


# ── Sub-schemas ───────────────────────────────────────────────────────────────

class TimestampedSegment(BaseModel):
    """A single timestamped segment from the Whisper output."""

    start: float = Field(description="Segment start time in seconds.")
    end: float = Field(description="Segment end time in seconds.")
    text: str = Field(description="Cleaned spoken text for this segment.")

    model_config = {"frozen": True}


# ── Requests ──────────────────────────────────────────────────────────────────

class TranscribeRequest(BaseModel):
    """Request body for POST /transcribe."""

    source_id: str = Field(
        description="Session ID returned by /process-youtube or /upload-audio."
    )

    model_config = {"frozen": True}


# ── Responses ─────────────────────────────────────────────────────────────────

class TranscriptResponse(BaseModel):
    """Full transcription result returned by POST /transcribe."""

    source_id: str = Field(description="Session ID of the transcribed source.")
    language: str = Field(description="Detected language code (e.g. 'en').")
    raw_transcript: str = Field(description="Verbatim Whisper output — no post-processing.")
    cleaned_transcript: str = Field(description="Cleaned, RAG-ready transcript text.")
    segments: list[TimestampedSegment] = Field(
        description="Ordered list of timestamped transcript segments."
    )
    duration_seconds: float = Field(description="Total audio duration processed.")
    word_count: int = Field(description="Approximate word count of cleaned transcript.")
    model_used: str = Field(description="Whisper model used for transcription.")
    processing_time_ms: float = Field(description="Transcription wall-clock time in ms.")
    message: str = Field(default="Transcription completed successfully.")

    model_config = {"frozen": True}


class TranscriptSearchRequest(BaseModel):
    """Request body for transcript keyword search."""

    source_id: str = Field(description="Session ID to search within.")
    query: str = Field(description="Search term to locate within the transcript.", min_length=1)

    model_config = {"frozen": True}


class TranscriptSearchResult(BaseModel):
    """A single matching segment from a transcript search."""

    segment_index: int
    start: float
    end: float
    text: str
    match_snippet: str = Field(description="Matched text with surrounding context.")

    model_config = {"frozen": True}


class TranscriptSearchResponse(BaseModel):
    """Response for transcript keyword search."""

    source_id: str
    query: str
    results: list[TranscriptSearchResult]
    total_matches: int

    model_config = {"frozen": True}
