"""
backend/app/core/logging.py
Structured logging using loguru with rotation and JSON support.
"""
from __future__ import annotations

import sys
from pathlib import Path
from typing import TYPE_CHECKING

from loguru import logger

if TYPE_CHECKING:
    from app.config.settings import Settings


def configure_logging(settings: "Settings") -> None:
    """
    Configure loguru logger.
    - Console: coloured human-readable output in dev; JSON in prod.
    - File: rotating daily logs, retained for 14 days.
    """
    logger.remove()  # remove default handler

    log_format_console = (
        "<green>{time:YYYY-MM-DD HH:mm:ss}</green> | "
        "<level>{level: <8}</level> | "
        "<cyan>{name}</cyan>:<cyan>{function}</cyan>:<cyan>{line}</cyan> | "
        "<level>{message}</level>"
    )

    log_format_file = (
        "{time:YYYY-MM-DD HH:mm:ss} | {level: <8} | "
        "{name}:{function}:{line} | {message}"
    )

    # ── Console handler ───────────────────────────────────────────────────────
    logger.add(
        sys.stdout,
        format=log_format_console if not settings.is_production else "{message}",
        level=settings.log_level,
        colorize=not settings.is_production,
        serialize=settings.is_production,  # JSON in production
        backtrace=settings.debug,
        diagnose=settings.debug,
    )

    # ── File handler ──────────────────────────────────────────────────────────
    log_file: Path = settings.log_dir / "whisperai_{time:YYYY-MM-DD}.log"
    logger.add(
        str(log_file),
        format=log_format_file,
        level=settings.log_level,
        rotation="00:00",       # new file each midnight
        retention="14 days",
        compression="zip",
        backtrace=True,
        diagnose=False,         # never leak locals to disk
        enqueue=True,           # async-safe
    )

    logger.info(
        "Logging configured | env={env} level={level}",
        env=settings.app_env,
        level=settings.log_level,
    )


__all__ = ["logger", "configure_logging"]
