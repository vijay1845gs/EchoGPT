"""
backend/app/utils/audio_utils.py
Low-level audio format utilities using pydub + ffmpeg.
All methods are stateless and reusable.
"""
from __future__ import annotations

import shutil
from pathlib import Path

from pydub import AudioSegment
from pydub.exceptions import CouldntDecodeError

from app.core.exceptions import UnsupportedAudioFormatError
from app.core.logging import logger

# Whisper expects 16kHz mono WAV (PCM 16-bit)
_WHISPER_SAMPLE_RATE: int = 16_000
_WHISPER_CHANNELS: int = 1
_WHISPER_SAMPLE_WIDTH: int = 2  # bytes → 16-bit

SUPPORTED_EXTENSIONS: frozenset[str] = frozenset({".mp3", ".wav", ".m4a", ".ogg", ".flac", ".webm", ".mp4", ".opus"})


def _assert_ffmpeg_available() -> None:
    """Raise RuntimeError if ffmpeg binary is not on PATH."""
    if shutil.which("ffmpeg") is None:
        raise RuntimeError(
            "ffmpeg not found on PATH. Install ffmpeg and ensure it is accessible."
        )


def load_audio(source_path: Path) -> AudioSegment:
    """
    Load an audio file into a pydub AudioSegment.

    Raises:
        UnsupportedAudioFormatError: if the file extension is not supported.
        UnsupportedAudioFormatError: if pydub/ffmpeg cannot decode the file.
    """
    suffix = source_path.suffix.lower()
    if suffix not in SUPPORTED_EXTENSIONS:
        raise UnsupportedAudioFormatError(
            f"Unsupported audio format: '{suffix}'",
            detail={"supported": sorted(SUPPORTED_EXTENSIONS)},
        )

    _assert_ffmpeg_available()

    try:
        segment = AudioSegment.from_file(str(source_path), format=suffix.lstrip("."))
        logger.debug(
            "Loaded audio | file={file} duration={dur:.1f}s channels={ch} rate={rate}",
            file=source_path.name,
            dur=len(segment) / 1000,
            ch=segment.channels,
            rate=segment.frame_rate,
        )
        return segment
    except CouldntDecodeError as exc:
        raise UnsupportedAudioFormatError(
            f"Could not decode audio file: {source_path.name}",
            detail=str(exc),
        ) from exc


def normalize_to_wav(source_path: Path, output_path: Path) -> Path:
    """
    Convert any supported audio file to Whisper-compatible WAV:
    - 16 kHz sample rate
    - Mono channel
    - 16-bit PCM

    Args:
        source_path: Input audio file (any supported format).
        output_path: Destination .wav file path (must end in .wav).

    Returns:
        Resolved path to the written WAV file.

    Raises:
        UnsupportedAudioFormatError: on decode failure.
        ValueError: if output_path does not have a .wav extension.
    """
    if output_path.suffix.lower() != ".wav":
        raise ValueError(f"output_path must end in .wav, got: {output_path.suffix}")

    # Skip conversion if already Whisper-compatible WAV
    if (
        source_path.suffix.lower() == ".wav"
        and _is_whisper_compatible(source_path)
    ):
        logger.debug("Audio already Whisper-compatible, copying | file={f}", f=source_path.name)
        shutil.copy2(source_path, output_path)
        return output_path.resolve()

    segment = load_audio(source_path)

    segment = (
        segment
        .set_frame_rate(_WHISPER_SAMPLE_RATE)
        .set_channels(_WHISPER_CHANNELS)
        .set_sample_width(_WHISPER_SAMPLE_WIDTH)
    )

    output_path.parent.mkdir(parents=True, exist_ok=True)
    segment.export(str(output_path), format="wav")

    logger.info(
        "Normalized audio to WAV | src={src} dst={dst} size={size}KB",
        src=source_path.name,
        dst=output_path.name,
        size=round(output_path.stat().st_size / 1024, 1),
    )
    return output_path.resolve()


def _is_whisper_compatible(wav_path: Path) -> bool:
    """Return True if a WAV file already meets Whisper's requirements."""
    try:
        seg = AudioSegment.from_wav(str(wav_path))
        return (
            seg.frame_rate == _WHISPER_SAMPLE_RATE
            and seg.channels == _WHISPER_CHANNELS
            and seg.sample_width == _WHISPER_SAMPLE_WIDTH
        )
    except Exception:  # noqa: BLE001
        return False


def get_audio_duration_seconds(audio_path: Path) -> float:
    """Return duration of an audio file in seconds."""
    segment = load_audio(audio_path)
    return round(len(segment) / 1000, 3)


def safe_delete(path: Path) -> None:
    """Delete a file silently; log a warning if it cannot be removed."""
    try:
        if path.exists():
            path.unlink()
            logger.debug("Deleted temp file | path={p}", p=path)
    except OSError as exc:
        logger.warning("Could not delete temp file | path={p} err={e}", p=path, e=exc)
