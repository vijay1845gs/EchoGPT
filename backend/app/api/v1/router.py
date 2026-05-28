"""
backend/app/api/v1/router.py
Aggregates all versioned route modules into a single APIRouter.
"""
from __future__ import annotations

from fastapi import APIRouter

from app.api.v1.routes.generate import router as generate_router
from app.api.v1.routes.health import router as health_router
from app.api.v1.routes.media import router as media_router
from app.api.v1.routes.rag import router as rag_router
from app.api.v1.routes.transcribe import router as transcribe_router

api_router = APIRouter()

# ── Registered routes ─────────────────────────────────────────────────────────
api_router.include_router(health_router, tags=["Health"])
api_router.include_router(media_router, prefix="/media", tags=["Media"])
api_router.include_router(transcribe_router, prefix="/transcribe", tags=["Transcription"])
api_router.include_router(rag_router, prefix="/ask", tags=["RAG"])
api_router.include_router(generate_router, tags=["Generation"])
