"""
backend/app/rag/prompt_builder.py
Production-grade prompt templates for Qwen2.5:3b via Ollama.
All prompts are grounded — the model is strictly instructed to
answer only from provided transcript context.
"""
from __future__ import annotations

from dataclasses import dataclass

from app.models.document import RetrievalResult


# ── Prompt result ─────────────────────────────────────────────────────────────

@dataclass(frozen=True, slots=True)
class BuiltPrompt:
    """
    Immutable container for an assembled LLM prompt.

    Attributes:
        system:   System instruction for the LLM.
        user:     User-turn message (context + query).
        prompt_type: "qa" | "summary" | "notes"
        context_chunks: Number of context chunks injected.
    """

    system: str
    user: str
    prompt_type: str
    context_chunks: int

    @property
    def token_estimate(self) -> int:
        """Rough token estimate (1 token ≈ 4 chars). For logging only."""
        return (len(self.system) + len(self.user)) // 4


# ── Shared system personas ────────────────────────────────────────────────────

_GROUNDING_RULE = (
    "You are given a transcript excerpt. "
    "Answer ONLY using information present in that transcript. "
    "If the information is not available, respond with: "
    '"I could not find that information in the transcript." '
    "Do not invent, assume, or infer beyond what is stated."
)

_QA_SYSTEM = (
    "You are a precise transcript assistant. "
    + _GROUNDING_RULE
    + " Keep your answer concise and factual."
)

_SUMMARY_SYSTEM = (
    "You are an expert summarizer. "
    "You are given segments of a spoken transcript. "
    "Produce a coherent, accurate summary that captures the main ideas, "
    "key points, and conclusions from the transcript only. "
    "Do not add outside knowledge. Write in clear, professional prose."
)

_NOTES_SYSTEM = (
    "You are a professional note-taker. "
    "You are given segments of a spoken transcript. "
    "Extract concise, structured notes in bullet-point format. "
    "Focus on: key facts, definitions, action items, decisions, and important names or numbers. "
    "Do not include information not present in the transcript."
)


# ── Prompt builder ────────────────────────────────────────────────────────────

class PromptBuilder:
    """
    Builds grounded, hallucination-resistant prompts for Qwen2.5:3b.
    All methods are stateless — no instance state is mutated.
    """

    # Maximum characters of context to include (guards against token overflow)
    _MAX_CONTEXT_CHARS: int = 3200  # ≈ 800 tokens — safe and fast on local CPU

    # ── Public API ────────────────────────────────────────────────────────────

    def build_qa_prompt(
        self,
        query: str,
        retrieval: RetrievalResult,
    ) -> BuiltPrompt:
        """
        Build a question-answering prompt grounded in retrieved context.

        Args:
            query:     The user's natural language question.
            retrieval: RetrievalResult from the Retriever.

        Returns:
            BuiltPrompt with system + user turns ready for Ollama.
        """
        if not retrieval.has_results:
            user_msg = (
                f"Question: {query}\n\n"
                "No relevant transcript context was found for this question."
            )
            return BuiltPrompt(
                system=_QA_SYSTEM,
                user=user_msg,
                prompt_type="qa",
                context_chunks=0,
            )

        context = self._assemble_context(retrieval, include_timestamps=True)
        user_msg = (
            f"TRANSCRIPT CONTEXT:\n{context}\n\n"
            f"QUESTION: {query}\n\n"
            "Answer based only on the transcript context above."
        )

        return BuiltPrompt(
            system=_QA_SYSTEM,
            user=user_msg,
            prompt_type="qa",
            context_chunks=len(retrieval.chunks),
        )

    def build_summary_prompt(
        self,
        retrieval: RetrievalResult,
        title: str = "",
    ) -> BuiltPrompt:
        """
        Build a summarization prompt from broad transcript coverage.

        Args:
            retrieval: RetrievalResult from Retriever.retrieve_for_summary().
            title:     Optional source title to orient the model.

        Returns:
            BuiltPrompt for summary generation.
        """
        context = self._assemble_context(retrieval, include_timestamps=False)
        title_line = f'Transcript title: "{title}"\n\n' if title else ""

        user_msg = (
            f"{title_line}"
            f"TRANSCRIPT SEGMENTS:\n{context}\n\n"
            "Write a comprehensive summary of this transcript. "
            "Structure your response as:\n"
            "1. **Overview** (2-3 sentences)\n"
            "2. **Key Points** (bullet list)\n"
            "3. **Conclusion** (1-2 sentences)"
        )

        return BuiltPrompt(
            system=_SUMMARY_SYSTEM,
            user=user_msg,
            prompt_type="summary",
            context_chunks=len(retrieval.chunks),
        )

    def build_notes_prompt(
        self,
        retrieval: RetrievalResult,
        title: str = "",
    ) -> BuiltPrompt:
        """
        Build a notes-extraction prompt from key-fact-dense chunks.

        Args:
            retrieval: RetrievalResult from Retriever.retrieve_for_notes().
            title:     Optional source title.

        Returns:
            BuiltPrompt for structured notes generation.
        """
        context = self._assemble_context(retrieval, include_timestamps=True)
        title_line = f'Source: "{title}"\n\n' if title else ""

        user_msg = (
            f"{title_line}"
            f"TRANSCRIPT SEGMENTS:\n{context}\n\n"
            "Extract structured notes from these transcript segments. "
            "Format your notes as:\n"
            "## Key Takeaways\n"
            "- (bullet points)\n\n"
            "## Important Facts & Figures\n"
            "- (bullet points)\n\n"
            "## Action Items / Decisions\n"
            "- (bullet points, or 'None mentioned' if absent)\n\n"
            "Only include information present in the transcript."
        )

        return BuiltPrompt(
            system=_NOTES_SYSTEM,
            user=user_msg,
            prompt_type="notes",
            context_chunks=len(retrieval.chunks),
        )

    # ── Private helpers ───────────────────────────────────────────────────────

    def _assemble_context(
        self,
        retrieval: RetrievalResult,
        include_timestamps: bool = True,
    ) -> str:
        """
        Concatenate retrieved chunks into a single context string.
        Truncates at _MAX_CONTEXT_CHARS to prevent token overflow.
        Each chunk is prefixed with its ordinal and optional timestamp.
        """
        parts: list[str] = []
        total_chars = 0

        for i, chunk in enumerate(retrieval.chunks, start=1):
            if include_timestamps and (chunk.start_time or chunk.end_time):
                header = f"[{i}] ({chunk.timestamp_label})"
            else:
                header = f"[{i}]"

            entry = f"{header}\n{chunk.text}"
            entry_chars = len(entry)

            if total_chars + entry_chars > self._MAX_CONTEXT_CHARS:
                # Append a truncation notice and stop
                parts.append("... [context truncated for length] ...")
                break

            parts.append(entry)
            total_chars += entry_chars

        return "\n\n".join(parts)
