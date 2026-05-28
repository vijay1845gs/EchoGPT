"""
backend/app/utils/text_utils.py
Stateless text preprocessing utilities for transcript cleaning and
normalization before RAG ingestion.
"""
from __future__ import annotations

import re
import unicodedata


# ── Compiled patterns (module-level for performance) ──────────────────────────

_RE_MULTI_SPACE: re.Pattern[str] = re.compile(r"[ \t]+")
_RE_MULTI_NEWLINE: re.Pattern[str] = re.compile(r"\n{3,}")
_RE_FILLER_WORDS: re.Pattern[str] = re.compile(
    r"\b(um+|uh+|hmm+|hm+|mhm+|erm+|err+|ah+|oh+|eh+)\b",
    flags=re.IGNORECASE,
)
_RE_STUTTER: re.Pattern[str] = re.compile(
    r"\b(\w{1,3})-\1\b",  # catches "I-I", "the-the", "so-so"
    flags=re.IGNORECASE,
)
_RE_REPEATED_PUNCT: re.Pattern[str] = re.compile(r"([.!?,;:])\1+")
_RE_SPACE_BEFORE_PUNCT: re.Pattern[str] = re.compile(r"\s+([.!?,;:])")
_RE_BRACKET_NOISE: re.Pattern[str] = re.compile(
    r"\[(?:music|applause|laughter|noise|silence|inaudible)[^\]]*\]",
    flags=re.IGNORECASE,
)
_RE_NON_PRINTABLE: re.Pattern[str] = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")


# ── Public API ────────────────────────────────────────────────────────────────

def clean_transcript(raw: str) -> str:
    """
    Full cleaning pipeline for a raw Whisper transcript.
    Designed to preserve semantic meaning while removing noise.

    Pipeline:
      1. Normalize unicode
      2. Remove non-printable characters
      3. Strip bracket noise annotations ([Music], [Applause] …)
      4. Remove common filler words
      5. Remove simple stutters
      6. Collapse repeated punctuation
      7. Fix space-before-punctuation
      8. Collapse multiple spaces
      9. Collapse excess blank lines
      10. Strip leading/trailing whitespace

    Args:
        raw: Raw transcript string from Whisper.

    Returns:
        Cleaned, normalized transcript string.
    """
    if not raw or not raw.strip():
        return ""

    text = _normalize_unicode(raw)
    text = _RE_NON_PRINTABLE.sub("", text)
    text = _RE_BRACKET_NOISE.sub("", text)
    text = _RE_FILLER_WORDS.sub("", text)
    text = _RE_STUTTER.sub(r"\1", text)
    text = _RE_REPEATED_PUNCT.sub(r"\1", text)
    text = _RE_SPACE_BEFORE_PUNCT.sub(r"\1", text)
    text = _RE_MULTI_SPACE.sub(" ", text)
    text = _RE_MULTI_NEWLINE.sub("\n\n", text)
    return text.strip()


def clean_segment_text(text: str) -> str:
    """
    Lightweight clean for individual timestamp segment text.
    Less aggressive than full transcript clean — preserves natural
    spoken phrasing within a segment.
    """
    if not text:
        return ""
    text = _normalize_unicode(text)
    text = _RE_NON_PRINTABLE.sub("", text)
    text = _RE_BRACKET_NOISE.sub("", text)
    text = _RE_MULTI_SPACE.sub(" ", text)
    return text.strip()


def normalize_whitespace(text: str) -> str:
    """Collapse all runs of whitespace to a single space and strip."""
    return _RE_MULTI_SPACE.sub(" ", text).strip()


def truncate_text(text: str, max_chars: int, ellipsis: str = "…") -> str:
    """
    Truncate text to max_chars at the nearest word boundary.
    Appends ellipsis if truncated.
    """
    if len(text) <= max_chars:
        return text
    truncated = text[:max_chars].rsplit(" ", 1)[0]
    return f"{truncated}{ellipsis}"


def split_into_sentences(text: str) -> list[str]:
    """
    Naïve sentence splitter on common terminal punctuation.
    Sufficient for transcript text; does not require nltk.
    """
    raw_sentences = re.split(r"(?<=[.!?])\s+", text)
    return [s.strip() for s in raw_sentences if s.strip()]


def estimate_word_count(text: str) -> int:
    """Return approximate word count of a text string."""
    return len(text.split())


# ── Private helpers ───────────────────────────────────────────────────────────

def _normalize_unicode(text: str) -> str:
    """
    Normalize to NFC form and replace common smart-quote / dash variants
    with ASCII equivalents for consistent downstream processing.
    """
    text = unicodedata.normalize("NFC", text)
    replacements: dict[str, str] = {
        "\u2018": "'",   # left single quotation mark
        "\u2019": "'",   # right single quotation mark
        "\u201c": '"',   # left double quotation mark
        "\u201d": '"',   # right double quotation mark
        "\u2013": "-",   # en dash
        "\u2014": "-",   # em dash
        "\u2026": "...", # horizontal ellipsis
        "\u00a0": " ",   # non-breaking space
    }
    for src, dst in replacements.items():
        text = text.replace(src, dst)
    return text
