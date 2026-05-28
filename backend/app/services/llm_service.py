"""
backend/app/services/llm_service.py
Ollama HTTP client service for local Qwen2.5:3b inference.
- Reuses a single httpx.Client across requests (connection pool)
- Non-streaming, synchronous completion
- Deterministic generation options for factual grounding
- Graceful degradation on Ollama unavailability
"""
from __future__ import annotations

import time
from dataclasses import dataclass

import httpx

from app.config.settings import Settings, get_settings
from app.core.exceptions import (
    LLMConnectionError,
    LLMResponseError,
    LLMTimeoutError,
)
from app.core.logging import logger
from app.rag.prompt_builder import BuiltPrompt, PromptBuilder
from app.rag.retriever import Retriever
from app.schemas.generation import (
    AskResponse,
    GenerationMetadata,
    LLMHealthResponse,
    NotesResponse,
    SummaryResponse,
)


# ── Generation options ────────────────────────────────────────────────────────

@dataclass(frozen=True, slots=True)
class _GenerationOptions:
    """
    Ollama generation parameters.
    Low temperature = deterministic, factual responses.
    """

    temperature: float = 0.1       # near-deterministic
    top_p: float = 0.9
    top_k: int = 40
    repeat_penalty: float = 1.1    # discourage repetition
    num_predict: int = 1024        # max output tokens
    stop: tuple[str, ...] = ()


_QA_OPTIONS = _GenerationOptions(temperature=0.1, num_predict=300)
_SUMMARY_OPTIONS = _GenerationOptions(temperature=0.2, num_predict=300)
_NOTES_OPTIONS = _GenerationOptions(temperature=0.1, num_predict=300)


# ── Service ───────────────────────────────────────────────────────────────────

class LLMService:
    """
    Thin, reusable Ollama HTTP client.
    All public methods accept a BuiltPrompt and return a typed schema object.

    The internal httpx.Client is created once and reused — avoids TCP
    handshake overhead on every inference call.
    """

    _GENERATE_PATH = "/api/generate"
    _TAGS_PATH = "/api/tags"

    def __init__(self, settings: Settings | None = None) -> None:
        self._settings: Settings = settings or get_settings()
        self._client: httpx.Client = httpx.Client(
            base_url=self._settings.ollama_base_url,
            timeout=httpx.Timeout(300.0),
            headers={"Content-Type": "application/json"},
        )
        self._prompt_builder = PromptBuilder()

    # ── Public API ────────────────────────────────────────────────────────────

    def generate_answer(
        self,
        query: str,
        retriever: Retriever,
        source_id: str | None = None,
    ) -> AskResponse:
        """
        Retrieve context and generate a grounded answer to a user question.

        Args:
            query:     Natural language user question.
            retriever: Retriever instance for semantic context lookup.
            source_id: Restrict retrieval to a single source session.

        Returns:
            AskResponse with grounded answer and source citations.
        """
        retrieval = retriever.retrieve(query=query, source_id=source_id)
        prompt = self._prompt_builder.build_qa_prompt(query=query, retrieval=retrieval)

        logger.info(
            "Generating answer | source={s} chunks={c} tokens≈{t}",
            s=source_id or "all",
            c=prompt.context_chunks,
            t=prompt.token_estimate,
        )

        answer, proc_ms = self._generate(prompt, _QA_OPTIONS)

        return AskResponse(
            answer=answer,
            query=query,
            source_chunks=[c.to_dict() for c in retrieval.chunks],
            metadata=self._metadata(
                source_id=source_id or "",
                prompt=prompt,
                proc_ms=proc_ms,
            ),
        )

    def generate_summary(
        self,
        source_id: str,
        retriever: Retriever,
        title: str = "",
    ) -> SummaryResponse:
        """
        Generate a structured summary of a transcript source.

        Args:
            source_id: session_id of the source to summarize.
            retriever: Retriever instance.
            title:     Optional source title for context.

        Returns:
            SummaryResponse with overview, key points and conclusion.
        """
        retrieval = retriever.retrieve_for_summary(source_id=source_id)
        prompt = self._prompt_builder.build_summary_prompt(retrieval=retrieval, title=title)

        logger.info(
            "Generating summary | source={s} chunks={c} tokens≈{t}",
            s=source_id,
            c=prompt.context_chunks,
            t=prompt.token_estimate,
        )

        summary, proc_ms = self._generate(prompt, _SUMMARY_OPTIONS)

        return SummaryResponse(
            summary=summary,
            title=title,
            word_count=len(summary.split()),
            metadata=self._metadata(source_id=source_id, prompt=prompt, proc_ms=proc_ms),
        )

    def generate_notes(
        self,
        source_id: str,
        retriever: Retriever,
        title: str = "",
    ) -> NotesResponse:
        """
        Generate structured bullet-point notes from a transcript source.

        Args:
            source_id: session_id of the source.
            retriever: Retriever instance.
            title:     Optional source title.

        Returns:
            NotesResponse with Markdown-formatted notes.
        """
        retrieval = retriever.retrieve_for_notes(source_id=source_id)
        prompt = self._prompt_builder.build_notes_prompt(retrieval=retrieval, title=title)

        logger.info(
            "Generating notes | source={s} chunks={c} tokens≈{t}",
            s=source_id,
            c=prompt.context_chunks,
            t=prompt.token_estimate,
        )

        notes, proc_ms = self._generate(prompt, _NOTES_OPTIONS)

        return NotesResponse(
            notes=notes,
            title=title,
            metadata=self._metadata(source_id=source_id, prompt=prompt, proc_ms=proc_ms),
        )

    def health_check(self) -> LLMHealthResponse:
        """
        Verify Ollama is reachable and the configured model is available.

        Returns:
            LLMHealthResponse — never raises; errors are captured in the response.
        """
        model = self._settings.ollama_model
        url = self._settings.ollama_base_url

        try:
            resp = self._client.get(self._TAGS_PATH, timeout=5.0)
            resp.raise_for_status()
            available_models: list[str] = [
                m.get("name", "") for m in resp.json().get("models", [])
            ]
            model_ready = any(model in m for m in available_models)

            if not model_ready:
                return LLMHealthResponse(
                    is_available=False,
                    model=model,
                    ollama_url=url,
                    error=(
                        f"Model '{model}' not found in Ollama. "
                        f"Run: ollama pull {model}"
                    ),
                )

            return LLMHealthResponse(is_available=True, model=model, ollama_url=url)

        except httpx.ConnectError:
            return LLMHealthResponse(
                is_available=False,
                model=model,
                ollama_url=url,
                error=f"Cannot connect to Ollama at {url}. Is Ollama running?",
            )
        except Exception as exc:  # noqa: BLE001
            return LLMHealthResponse(
                is_available=False,
                model=model,
                ollama_url=url,
                error=str(exc),
            )

    def close(self) -> None:
        """Explicitly close the underlying HTTP client. Call on app shutdown."""
        self._client.close()

    # ── Private helpers ───────────────────────────────────────────────────────

    def _generate(
        self,
        prompt: BuiltPrompt,
        options: _GenerationOptions,
    ) -> tuple[str, float]:
        """
        Execute a completion request against Ollama /api/generate.

        Args:
            prompt:  BuiltPrompt with system + user turns.
            options: Generation hyperparameters.

        Returns:
            Tuple of (response_text, processing_time_ms).

        Raises:
            LLMConnectionError: Ollama is unreachable.
            LLMTimeoutError:    Request exceeded configured timeout.
            LLMResponseError:   Non-2xx response or empty/malformed output.
        """
        payload = {
            "model": self._settings.ollama_model,
            "prompt": self._format_full_prompt(prompt),
            "system": prompt.system,
            "stream": False,
            "options": {
                "temperature": options.temperature,
                "top_p": options.top_p,
                "top_k": options.top_k,
                "repeat_penalty": options.repeat_penalty,
                "num_predict": options.num_predict,
            },
        }

        t0 = time.perf_counter()
        try:
            response = self._client.post(self._GENERATE_PATH, json=payload)
            response.raise_for_status()
        except httpx.ConnectError as exc:
            raise LLMConnectionError(
                "Ollama is not reachable. Ensure Ollama is running locally.",
                detail=str(exc),
            ) from exc
        except httpx.TimeoutException as exc:
            raise LLMTimeoutError(
                f"Ollama request timed out after {self._settings.ollama_timeout}s.",
                detail=str(exc),
            ) from exc
        except httpx.HTTPStatusError as exc:
            raise LLMResponseError(
                f"Ollama returned HTTP {exc.response.status_code}.",
                detail=exc.response.text[:500],
            ) from exc

        proc_ms = (time.perf_counter() - t0) * 1000

        body = response.json()
        text: str = body.get("response", "").strip()

        if not text:
            raise LLMResponseError(
                "Ollama returned an empty response.",
                detail={"model": self._settings.ollama_model, "body": body},
            )

        logger.info(
            "LLM generation done | type={t} tokens_out≈{tok} elapsed={e:.0f}ms",
            t=prompt.prompt_type,
            tok=len(text.split()),
            e=proc_ms,
        )

        return text, round(proc_ms, 2)

    @staticmethod
    def _format_full_prompt(prompt: BuiltPrompt) -> str:
        """
        Format system + user turns into Qwen2.5 chat template.
        Qwen2.5 uses the standard ChatML format:
          <|im_start|>system … <|im_end|>
          <|im_start|>user … <|im_end|>
          <|im_start|>assistant
        """
        return (
            f"<|im_start|>system\n{prompt.system}<|im_end|>\n"
            f"<|im_start|>user\n{prompt.user}<|im_end|>\n"
            f"<|im_start|>assistant\n"
        )

    def _metadata(
        self,
        source_id: str,
        prompt: BuiltPrompt,
        proc_ms: float,
    ) -> GenerationMetadata:
        return GenerationMetadata(
            source_id=source_id,
            model_used=self._settings.ollama_model,
            prompt_type=prompt.prompt_type,
            context_chunks=prompt.context_chunks,
            processing_time_ms=proc_ms,
        )
