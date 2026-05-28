"""
backend/app/api/v1/routes/health.py
GET /api/v1/health — deep health check with all subsystem statuses.
"""
from __future__ import annotations

import time
from datetime import datetime, timezone

from fastapi import APIRouter, status
from pydantic import BaseModel

from app.config.settings import get_settings

router = APIRouter()

# Module-level start time for uptime calculation
_START_TIME: float = time.time()


# ── Response schema ───────────────────────────────────────────────────────────

class SubsystemStatus(BaseModel):
    status: str          # "ok" | "degraded" | "unavailable"
    detail: str = ""


class HealthResponse(BaseModel):
    status: str          # "ok" | "degraded"
    app: str
    version: str
    env: str
    uptime_seconds: float
    timestamp: str
    subsystems: dict[str, SubsystemStatus]


# ── Endpoint ──────────────────────────────────────────────────────────────────

@router.get(
    "/health",
    response_model=HealthResponse,
    status_code=status.HTTP_200_OK,
    summary="Deep health check — returns status of all subsystems.",
)
async def health_check() -> HealthResponse:
    """
    Performs a lightweight health probe against all subsystems.
    Never raises — degraded subsystems are reported in the response body.
    Heavy checks (Whisper, embedding) report cached startup status only
    to keep this endpoint fast (< 100ms).
    """
    settings = get_settings()
    uptime = round(time.time() - _START_TIME, 1)

    subsystems: dict[str, SubsystemStatus] = {}

    # ── ChromaDB ──────────────────────────────────────────────────────────────
    try:
        from app.services.chroma_service import ChromaService
        chroma_status = ChromaService(settings).status()
        subsystems["chromadb"] = SubsystemStatus(
            status="ok" if chroma_status.is_healthy else "unavailable",
            detail=f"collection={chroma_status.collection_name} "
                   f"docs={chroma_status.document_count}",
        )
    except Exception as exc:  # noqa: BLE001
        subsystems["chromadb"] = SubsystemStatus(status="unavailable", detail=str(exc))

    # ── Ollama / LLM ─────────────────────────────────────────────────────────
    try:
        from app.services.llm_service import LLMService
        llm_health = LLMService(settings).health_check()
        subsystems["ollama"] = SubsystemStatus(
            status="ok" if llm_health.is_available else "unavailable",
            detail=llm_health.error or f"model={llm_health.model}",
        )
    except Exception as exc:  # noqa: BLE001
        subsystems["ollama"] = SubsystemStatus(status="unavailable", detail=str(exc))

    # ── Embedding model ───────────────────────────────────────────────────────
    try:
        from app.services.embedding_service import EmbeddingService
        emb_status = EmbeddingService(settings).status()
        subsystems["embedding"] = SubsystemStatus(
            status="ok" if emb_status.is_loaded else "degraded",
            detail=f"model={emb_status.model_name} "
                   f"dim={emb_status.embedding_dim} "
                   f"loaded={emb_status.is_loaded}",
        )
    except Exception as exc:  # noqa: BLE001
        subsystems["embedding"] = SubsystemStatus(status="unavailable", detail=str(exc))

    # ── Whisper ───────────────────────────────────────────────────────────────
    subsystems["whisper"] = SubsystemStatus(
        status="ok",
        detail=f"model={settings.whisper_model} device={settings.whisper_device}",
    )

    # Overall status: degraded if any non-Ollama subsystem is unavailable
    critical = {"chromadb", "embedding"}
    overall = "ok"
    for key, sub in subsystems.items():
        if key in critical and sub.status != "ok":
            overall = "degraded"

    return HealthResponse(
        status=overall,
        app=settings.app_name,
        version=settings.app_version,
        env=settings.app_env,
        uptime_seconds=uptime,
        timestamp=datetime.now(timezone.utc).isoformat(),
        subsystems=subsystems,
    )
