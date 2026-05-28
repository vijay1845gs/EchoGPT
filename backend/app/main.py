"""
backend/app/main.py
FastAPI application factory with production-grade lifespan management.

Startup sequence:
  1. Configure structured logging
  2. Warm Whisper model          (fatal on failure)
  3. Warm embedding model        (fatal on failure)
  4. Verify ChromaDB collection  (fatal on failure)
  5. Check Ollama connectivity   (warning only — non-blocking)

Shutdown sequence:
  1. Close LLM service HTTP client
  2. Log shutdown
"""
from __future__ import annotations

import time
from contextlib import asynccontextmanager
from typing import AsyncGenerator

from fastapi import FastAPI

from app.config.settings import Settings, get_settings
from app.core.exceptions import register_exception_handlers
from app.core.logging import configure_logging, logger
from app.middleware.cors import register_cors
from app.middleware.request_id import RequestIDMiddleware


# ── Startup helpers ───────────────────────────────────────────────────────────

def _warm_whisper(settings: Settings) -> None:
    """Pre-load Whisper model. Fatal on failure."""
    from app.services.transcription_service import TranscriptionService
    try:
        svc = TranscriptionService(settings)
        svc.warm_up()
    except Exception as exc:
        logger.critical("Whisper warm-up failed | err={e}", e=exc)
        raise RuntimeError(f"Whisper model could not be loaded: {exc}") from exc


def _warm_embeddings(settings: Settings) -> None:
    """Pre-load sentence-transformer model. Fatal on failure."""
    from app.services.embedding_service import EmbeddingService
    try:
        svc = EmbeddingService(settings)
        svc.warm_up()
    except Exception as exc:
        logger.critical("Embedding model warm-up failed | err={e}", e=exc)
        raise RuntimeError(f"Embedding model could not be loaded: {exc}") from exc


def _init_chromadb(settings: Settings) -> None:
    """Create/verify ChromaDB collection. Fatal on failure."""
    from app.services.chroma_service import ChromaService
    try:
        svc = ChromaService(settings)
        status = svc.status()
        if not status.is_healthy:
            raise RuntimeError("ChromaDB reported unhealthy status on init.")
        logger.info(
            "ChromaDB ready | collection={c} docs={d}",
            c=status.collection_name,
            d=status.document_count,
        )
    except Exception as exc:
        logger.critical("ChromaDB initialization failed | err={e}", e=exc)
        raise RuntimeError(f"ChromaDB could not be initialized: {exc}") from exc


def _check_ollama(settings: Settings) -> None:
    """
    Probe Ollama connectivity. Non-blocking — logs warning only.
    Ollama may be started separately or after the API boots.
    """
    from app.services.llm_service import LLMService
    try:
        svc = LLMService(settings)
        health = svc.health_check()
        if health.is_available:
            logger.info(
                "Ollama ready | model={m} url={u}",
                m=health.model,
                u=health.ollama_url,
            )
        else:
            logger.warning(
                "Ollama unavailable at startup | reason={r} — "
                "generation endpoints will fail until Ollama is running.",
                r=health.error,
            )
        svc.close()
    except Exception as exc:  # noqa: BLE001
        logger.warning("Ollama health check raised | err={e}", e=exc)


# ── Application factory ───────────────────────────────────────────────────────

def _create_app(settings: Settings) -> FastAPI:
    """Construct, configure, and return the FastAPI application."""

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
        boot_start = time.perf_counter()

        # ── Startup ───────────────────────────────────────────────────────────
        configure_logging(settings)
        logger.info(
            "═══ Starting {name} v{version} [{env}] ═══",
            name=settings.app_name,
            version=settings.app_version,
            env=settings.app_env,
        )

        logger.info("Step 1/4 — Warming Whisper model [{m}] ...", m=settings.whisper_model)
        _warm_whisper(settings)

        logger.info(
            "Step 2/4 — Warming embedding model [{m}] ...",
            m=settings.embedding_model,
        )
        _warm_embeddings(settings)

        logger.info("Step 3/4 — Initializing ChromaDB ...")
        _init_chromadb(settings)

        logger.info("Step 4/4 — Checking Ollama [{m}] ...", m=settings.ollama_model)
        _check_ollama(settings)

        boot_ms = round((time.perf_counter() - boot_start) * 1000)
        logger.info(
            "═══ {name} ready in {ms}ms | "
            "http://{host}:{port}/docs ═══",
            name=settings.app_name,
            ms=boot_ms,
            host=settings.host,
            port=settings.port,
        )

        yield

        # ── Shutdown ──────────────────────────────────────────────────────────
        logger.info("Shutting down {name} — closing resources ...", name=settings.app_name)
        try:
            from app.services.llm_service import LLMService
            LLMService(settings).close()
        except Exception as exc:  # noqa: BLE001
            logger.warning("LLM client close error | err={e}", e=exc)
        logger.info("═══ {name} shut down cleanly ═══", name=settings.app_name)

    app = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        description=(
            "Universal Media Knowledge Assistant — "
            "RAG-powered Q&A, summaries, and notes over audio/video transcripts."
        ),
        contact={"name": "WhisperAI", "url": "http://localhost:5173"},
        license_info={"name": "MIT"},
        docs_url="/docs" if not settings.is_production else None,
        redoc_url="/redoc" if not settings.is_production else None,
        openapi_url="/openapi.json" if not settings.is_production else None,
        lifespan=lifespan,
    )

    # ── Middleware (outermost registered first) ───────────────────────────────
    app.add_middleware(RequestIDMiddleware)
    register_cors(app, settings)

    # ── Exception handlers ────────────────────────────────────────────────────
    register_exception_handlers(app)

    # ── Routers (deferred import avoids circular deps at module load) ─────────
    from app.api.v1.router import api_router  # noqa: PLC0415
    app.include_router(api_router, prefix="/api/v1")

    return app


# ── Module-level app instance (consumed by uvicorn) ──────────────────────────
settings: Settings = get_settings()
app: FastAPI = _create_app(settings)
