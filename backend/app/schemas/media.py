"""
backend/app/schemas/media.py
Pydantic request/response schemas for media ingestion endpoints.
"""
from __future__ import annotations

from pydantic import BaseModel, Field, HttpUrl, field_validator


# ── Requests ──────────────────────────────────────────────────────────────────

class YouTubeRequest(BaseModel):
    """Request body for POST /process-youtube."""

    url: str = Field(
        description="Public YouTube video URL.",
        examples=["https://www.youtube.com/watch?v=dQw4w9WgXcQ"],
    )

    @field_validator("url")
    @classmethod
    def validate_youtube_url(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("URL must not be empty.")
        valid_hosts = ("youtube.com/watch", "youtu.be/", "youtube.com/shorts/")
        if not any(h in v.lower() for h in valid_hosts):
            raise ValueError(
                "URL must be a valid YouTube link "
                "(youtube.com/watch, youtu.be/, or youtube.com/shorts/)."
            )
        return v

    model_config = {"frozen": True}


# ── Responses ─────────────────────────────────────────────────────────────────

class MediaUploadResponse(BaseModel):
    """Response for POST /upload-audio."""

    source_id: str = Field(description="Unique session ID for this media source.")
    original_filename: str = Field(description="Original filename as uploaded.")
    source_type: str = Field(description="'upload'")
    duration_seconds: float = Field(description="Audio duration in seconds.")
    file_size_kb: float = Field(description="Uploaded file size in kilobytes.")
    message: str = Field(default="Audio uploaded and normalized successfully.")

    model_config = {"frozen": True}


class ProcessMediaResponse(BaseModel):
    """Response for POST /process-youtube."""

    source_id: str = Field(description="Unique session ID for this media source.")
    title: str = Field(description="YouTube video title.")
    source_type: str = Field(description="'youtube'")
    duration_seconds: float = Field(description="Audio duration in seconds.")
    uploader: str = Field(default="", description="YouTube channel name.")
    thumbnail: str = Field(default="", description="Thumbnail URL.")
    message: str = Field(default="YouTube audio extracted and normalized successfully.")

    model_config = {"frozen": True}
