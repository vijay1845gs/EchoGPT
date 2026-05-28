"""
backend/app/schemas/rag.py
Pydantic request schemas for RAG and generation endpoints.
Response schemas are re-exported from schemas/generation.py.
"""
from __future__ import annotations

from pydantic import BaseModel, Field, field_validator


# ── Requests ──────────────────────────────────────────────────────────────────

class AskRequest(BaseModel):
    """Request body for POST /ask."""

    source_id: str = Field(
        description="Session ID returned by ingestion + transcription."
    )
    query: str = Field(
        description="Natural language question about the transcript content.",
        min_length=1,
        max_length=1000,
    )
    top_k: int | None = Field(
        default=None,
        ge=1,
        le=20,
        description="Maximum context chunks to retrieve. Defaults to settings value.",
    )
    similarity_threshold: float = Field(
        default=0.30,
        ge=0.0,
        le=1.0,
        description="Minimum cosine similarity score for retrieved chunks.",
    )

    @field_validator("query")
    @classmethod
    def strip_query(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("Query must not be empty or whitespace.")
        return v

    model_config = {"frozen": True}


class SummaryRequest(BaseModel):
    """Request body for POST /summary."""

    source_id: str = Field(
        description="Session ID of the source to summarize."
    )
    title: str = Field(
        default="",
        max_length=300,
        description="Optional source title to provide context to the LLM.",
    )
    top_k: int = Field(
        default=20,
        ge=5,
        le=50,
        description="Number of chunks to use as summary context.",
    )

    model_config = {"frozen": True}


class NotesRequest(BaseModel):
    """Request body for POST /notes."""

    source_id: str = Field(
        description="Session ID of the source to generate notes from."
    )
    title: str = Field(
        default="",
        max_length=300,
        description="Optional source title.",
    )
    top_k: int = Field(
        default=15,
        ge=5,
        le=40,
        description="Number of key-fact-dense chunks to retrieve for notes.",
    )

    model_config = {"frozen": True}
