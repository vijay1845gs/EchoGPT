"""
backend/app/schemas/generation.py
Pydantic response schemas for all LLM-generated content.
Used as API response models and as internal typed transfer objects.
"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from pydantic import BaseModel, Field, computed_field


# ── Metadata ──────────────────────────────────────────────────────────────────

class GenerationMetadata(BaseModel):
    """Execution metadata attached to every LLM generation response."""

    source_id: str = Field(description="Session ID of the originating media source.")
    model_used: str = Field(description="LLM model identifier used for generation.")
    prompt_type: str = Field(description="One of: 'qa', 'summary', 'notes'.")
    context_chunks: int = Field(description="Number of transcript chunks injected as context.")
    processing_time_ms: float = Field(description="Total generation wall-clock time in ms.")
    generated_at: str = Field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat(),
        description="ISO-8601 UTC timestamp of generation.",
    )

    model_config = {"frozen": True}


# ── QA ────────────────────────────────────────────────────────────────────────

class AskResponse(BaseModel):
    """Response schema for POST /ask."""

    answer: str = Field(description="LLM-generated answer grounded in transcript context.")
    query: str = Field(description="The original user question.")
    source_chunks: list[dict[str, Any]] = Field(
        default_factory=list,
        description="Retrieved source chunks used as context (for citation).",
    )
    metadata: GenerationMetadata

    @computed_field  # type: ignore[misc]
    @property
    def has_answer(self) -> bool:
        """False when the LLM returned a 'not found' fallback."""
        not_found_phrases = (
            "i could not find",
            "not available in the transcript",
            "no relevant",
        )
        return not any(p in self.answer.lower() for p in not_found_phrases)

    model_config = {"frozen": True}


# ── Summary ───────────────────────────────────────────────────────────────────

class SummaryResponse(BaseModel):
    """Response schema for POST /summary."""

    summary: str = Field(description="LLM-generated summary of the transcript.")
    title: str = Field(default="", description="Source title if available.")
    word_count: int = Field(description="Approximate word count of the summary.")
    metadata: GenerationMetadata

    model_config = {"frozen": True}


# ── Notes ─────────────────────────────────────────────────────────────────────

class NotesResponse(BaseModel):
    """Response schema for POST /notes."""

    notes: str = Field(description="LLM-generated structured notes in Markdown format.")
    title: str = Field(default="", description="Source title if available.")
    metadata: GenerationMetadata

    model_config = {"frozen": True}


# ── LLM health ────────────────────────────────────────────────────────────────

class LLMHealthResponse(BaseModel):
    """Ollama connectivity and model availability status."""

    is_available: bool
    model: str
    ollama_url: str
    error: str | None = None

    model_config = {"frozen": True}
