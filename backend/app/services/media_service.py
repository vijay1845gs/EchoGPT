"""
backend/app/services/media_service.py
Handles all media ingestion:
  - YouTube URL → downloaded + normalized WAV
  - Uploaded audio file → validated + normalized WAV
All output files are UUID-named under settings-controlled paths.
"""
from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from pathlib import Path

import yt_dlp

from app.config.settings import Settings, get_settings
from app.core.exceptions import (
    FileSizeLimitExceededError,
    InvalidMediaURLError,
    MediaDownloadError,
    UnsupportedAudioFormatError,
)
from app.core.logging import logger
from app.utils.audio_utils import (
    SUPPORTED_EXTENSIONS,
    get_audio_duration_seconds,
    normalize_to_wav,
    safe_delete,
)

# ── Modern browser user-agent (reduces 403 rejections) ───────────────────────
_CHROME_UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/124.0.0.0 Safari/537.36"
)


# ── Domain result ─────────────────────────────────────────────────────────────

@dataclass(frozen=True, slots=True)
class IngestedMedia:
    """Immutable result returned after successful media ingestion."""

    session_id: str
    wav_path: Path                  # Whisper-ready 16kHz mono WAV
    original_filename: str
    source_type: str                # "youtube" | "upload"
    duration_seconds: float
    title: str = ""
    metadata: dict = field(default_factory=dict)


# ── Service ───────────────────────────────────────────────────────────────────

class MediaService:
    """
    Orchestrates media ingestion from YouTube URLs and direct audio uploads.
    Owns the full lifecycle: download → convert → persist → cleanup.
    """

    def __init__(self, settings: Settings | None = None) -> None:
        self._settings: Settings = settings or get_settings()
        self._audio_dir: Path = self._settings.storage_audio_dir
        self._audio_dir.mkdir(parents=True, exist_ok=True)

    # ── Public API ────────────────────────────────────────────────────────────

    def ingest_youtube(self, url: str) -> IngestedMedia:
        """
        Download audio from a YouTube URL and normalize to WAV.

        Args:
            url: Public YouTube video URL.

        Returns:
            IngestedMedia with session_id and wav_path populated.

        Raises:
            InvalidMediaURLError:  URL is malformed or not a YouTube link.
            MediaDownloadError:    yt-dlp failed to extract/download the media.
        """
        self._validate_youtube_url(url)
        session_id = self._new_session_id()
        raw_path = self._audio_dir / f"{session_id}_raw"

        logger.info(
            "Starting YouTube download | session={sid} url={url}",
            sid=session_id,
            url=url,
        )

        info = self._ydlp_download(url, raw_path)
        downloaded = self._resolve_downloaded_file(raw_path)

        try:
            wav_path = self._audio_dir / f"{session_id}.wav"
            normalize_to_wav(downloaded, wav_path)
            duration = get_audio_duration_seconds(wav_path)
        finally:
            safe_delete(downloaded)

        logger.info(
            "YouTube ingest complete | session={sid} duration={dur:.1f}s",
            sid=session_id,
            dur=duration,
        )

        return IngestedMedia(
            session_id=session_id,
            wav_path=wav_path,
            original_filename=f"{info.get('title', session_id)}.wav",
            source_type="youtube",
            duration_seconds=duration,
            title=info.get("title", ""),
            metadata={
                "uploader": info.get("uploader", ""),
                "upload_date": info.get("upload_date", ""),
                "webpage_url": info.get("webpage_url", url),
                "thumbnail": info.get("thumbnail", ""),
            },
        )

    def ingest_upload(
        self,
        file_bytes: bytes,
        original_filename: str,
    ) -> IngestedMedia:
        """
        Validate, store and normalize an uploaded audio file.

        Args:
            file_bytes:        Raw bytes of the uploaded file.
            original_filename: Original filename as provided by the client.

        Returns:
            IngestedMedia with session_id and wav_path populated.

        Raises:
            UnsupportedAudioFormatError: File extension not in allowed list.
            FileSizeLimitExceededError:  File exceeds configured max size.
            MediaDownloadError:          Audio conversion failed.
        """
        self._validate_upload(file_bytes, original_filename)

        session_id = self._new_session_id()
        suffix = Path(original_filename).suffix.lower()
        raw_path = self._audio_dir / f"{session_id}_raw{suffix}"
        wav_path = self._audio_dir / f"{session_id}.wav"

        logger.info(
            "Processing upload | session={sid} filename={fn} size={sz}KB",
            sid=session_id,
            fn=original_filename,
            sz=round(len(file_bytes) / 1024, 1),
        )

        try:
            raw_path.write_bytes(file_bytes)
            normalize_to_wav(raw_path, wav_path)
            duration = get_audio_duration_seconds(wav_path)
        except Exception as exc:
            safe_delete(wav_path)
            raise MediaDownloadError(
                f"Failed to process uploaded file: {original_filename}",
                detail=str(exc),
            ) from exc
        finally:
            safe_delete(raw_path)

        logger.info(
            "Upload ingest complete | session={sid} duration={dur:.1f}s",
            sid=session_id,
            dur=duration,
        )

        return IngestedMedia(
            session_id=session_id,
            wav_path=wav_path,
            original_filename=original_filename,
            source_type="upload",
            duration_seconds=duration,
        )

    def cleanup_session(self, session_id: str) -> None:
        """Remove all files associated with a session from disk."""
        for f in self._audio_dir.glob(f"{session_id}*"):
            safe_delete(f)
        logger.info("Session cleaned up | session={sid}", sid=session_id)

    # ── Private helpers ───────────────────────────────────────────────────────

    @staticmethod
    def _new_session_id() -> str:
        return uuid.uuid4().hex

    def _validate_youtube_url(self, url: str) -> None:
        url_lower = url.strip().lower()
        valid_hosts = ("youtube.com/watch", "youtu.be/", "youtube.com/shorts/")
        if not any(h in url_lower for h in valid_hosts):
            raise InvalidMediaURLError(
                "URL does not appear to be a valid YouTube link.",
                detail={"url": url},
            )

    def _validate_upload(self, file_bytes: bytes, filename: str) -> None:
        suffix = Path(filename).suffix.lower()
        if suffix not in SUPPORTED_EXTENSIONS:
            raise UnsupportedAudioFormatError(
                f"File type '{suffix}' is not supported.",
                detail={"supported": sorted(SUPPORTED_EXTENSIONS)},
            )
        max_bytes = self._settings.max_upload_size_bytes
        if len(file_bytes) > max_bytes:
            raise FileSizeLimitExceededError(
                f"File exceeds maximum allowed size of "
                f"{self._settings.max_upload_size_mb} MB.",
                detail={"size_mb": round(len(file_bytes) / (1024 ** 2), 2)},
            )

    def _ydlp_download(self, url: str, output_template: Path) -> dict:
        """
        Run yt-dlp in audio-only mode with anti-bot mitigations.

        Mitigations applied:
          - Modern Chrome user-agent header
          - Cookie-less browser impersonation via extractor_args
          - Retry logic for transient 403/429 responses
          - Certificate bypass for restrictive networks
          - Geo-bypass for region-locked content

        Returns the info dict on success.
        Raises MediaDownloadError on failure.
        """
        ydl_opts: dict = {
            # ── Output ────────────────────────────────────────────────────────
            "format": "bestaudio/best",
            "outtmpl": f"{output_template}.%(ext)s",
            "noplaylist": True,

            # ── Silence ───────────────────────────────────────────────────────
            "quiet": True,
            "no_warnings": True,

            # ── Retry / resilience ────────────────────────────────────────────
            "retries": 5,
            "fragment_retries": 5,
            "extractor_retries": 5,
            "skip_unavailable_fragments": True,

            # ── Anti-bot / geo ────────────────────────────────────────────────
            "nocheckcertificate": True,
            "geo_bypass": True,

            # ── Headers ───────────────────────────────────────────────────────
            "http_headers": {
                "User-Agent": _CHROME_UA,
                "Accept-Language": "en-US,en;q=0.9",
                "Accept": (
                    "text/html,application/xhtml+xml,application/xml;"
                    "q=0.9,image/avif,image/webp,*/*;q=0.8"
                ),
                "Referer": "https://www.youtube.com/",
            },

            # ── YouTube-specific extractor args (reduces bot detection) ───────
            "extractor_args": {
                "youtube": {
                    "player_client": ["android", "web"],
                    "skip": ["hls", "dash"],
                }
            },

            # ── No post-processing — we handle conversion ourselves ────────────
            "postprocessors": [],
        }

        try:
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                info: dict = ydl.extract_info(url, download=True)
                return info or {}

        except yt_dlp.utils.DownloadError as exc:
            err_str = str(exc).lower()

            if "403" in err_str or "forbidden" in err_str:
                raise MediaDownloadError(
                    "YouTube rejected the request (HTTP 403 Forbidden). "
                    "This is usually a temporary restriction. "
                    "Wait a few minutes and try again, or try a different video.",
                    detail=str(exc),
                ) from exc

            if "429" in err_str or "too many requests" in err_str:
                raise MediaDownloadError(
                    "YouTube is rate-limiting requests (HTTP 429). "
                    "Please wait a few minutes before trying again.",
                    detail=str(exc),
                ) from exc

            if "private" in err_str or "not available" in err_str:
                raise MediaDownloadError(
                    "This YouTube video is private or unavailable in your region.",
                    detail=str(exc),
                ) from exc

            if "sign in" in err_str or "login" in err_str:
                raise MediaDownloadError(
                    "This YouTube video requires sign-in to access.",
                    detail=str(exc),
                ) from exc

            raise MediaDownloadError(
                "yt-dlp failed to download the video.",
                detail=str(exc),
            ) from exc

        except Exception as exc:
            raise MediaDownloadError(
                "Unexpected error during YouTube download.",
                detail=str(exc),
            ) from exc

    def _resolve_downloaded_file(self, stem: Path) -> Path:
        """
        yt-dlp appends the real extension to the output template stem.
        Find and return the actual file written to disk.

        Raises:
            MediaDownloadError: if no matching file is found.
        """
        if stem.exists():
            return stem

        parent = stem.parent
        candidates = list(parent.glob(f"{stem.name}.*"))
        if not candidates:
            raise MediaDownloadError(
                "yt-dlp reported success but no output file was found.",
                detail={"expected_stem": str(stem)},
            )
        preferred = (".webm", ".m4a", ".mp4", ".ogg", ".opus", ".mp3")
        for ext in preferred:
            for c in candidates:
                if c.suffix.lower() == ext:
                    return c
        return candidates[0]
