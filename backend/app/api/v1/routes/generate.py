"""
backend/app/api/v1/routes/generate.py
Generation endpoints for summary and notes.

Routes:
  POST /summary — generate a structured transcript summary
  POST /notes   — generate structured bullet-point notes
"""
from __future__ import annotations

from functools import lru_cache

from fastapi import APIRouter, Depends, status

from app.core.logging import logger
from app.rag.pipeline import RAGPipeline
from app.schemas.generation import NotesResponse, SummaryResponse
from app.schemas.rag import NotesRequest, SummaryRequest

router = APIRouter()


# ── Dependency ────────────────────────────────────────────────────────────────

@lru_cache(maxsize=1)
def _get_pipeline() -> RAGPipeline:
    """Singleton RAGPipeline shared with rag.py — same underlying services."""
    return RAGPipeline()


# ── Endpoints ─────────────────────────────────────────────────────────────────

@router.post(
    "/summary",
    response_model=SummaryResponse,
    status_code=status.HTTP_200_OK,
    summary="Generate a structured summary from an indexed transcript.",
)
async def summary(
    body: SummaryRequest,
    pipeline: RAGPipeline = Depends(_get_pipeline),
) -> SummaryResponse:
    """
    Generate a comprehensive summary of the transcript associated with
    `source_id`. The summary includes:
    - Overview (2-3 sentences)
    - Key Points (bullet list)
    - Conclusion (1-2 sentences)

    The source must have been ingested and transcribed first.
    Generation is performed by Qwen2.5:3b via Ollama.
    """
    logger.info("POST /summary | source={s}", s=body.source_id)

    return pipeline.summarize(
        source_id=body.source_id,
        title=body.title,
        top_k=body.top_k,
    )


@router.post(
    "/notes",
    response_model=NotesResponse,
    status_code=status.HTTP_200_OK,
    summary="Generate structured bullet-point notes from an indexed transcript.",
)
async def notes(
    body: NotesRequest,
    pipeline: RAGPipeline = Depends(_get_pipeline),
) -> NotesResponse:
    """
    Extract structured notes from the transcript associated with `source_id`.
    Notes are formatted in Markdown with sections:
    - Key Takeaways
    - Important Facts & Figures
    - Action Items / Decisions

    The source must have been ingested and transcribed first.
    Generation is performed by Qwen2.5:3b via Ollama.
    """
    logger.info("POST /notes | source={s}", s=body.source_id)

    return pipeline.generate_notes(
        source_id=body.source_id,
        title=body.title,
        top_k=body.top_k,
    )
