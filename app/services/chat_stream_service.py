"""Payloads of the chat SSE events. Since BR-17 (ADR 0006) the chat job builds them and the API
relays them from the answer's Redis Stream (``chat_generation_service``)."""

from __future__ import annotations

from typing import Any

from app.chat.models import ChatAnswerResult
from app.core.config import Settings
from app.llm.provider_names import (
    ANTHROPIC_PROVIDER,
    AZURE_OPENAI_PROVIDER,
    GEMINI_PROVIDER,
    LM_STUDIO_PROVIDER,
    OLLAMA_PROVIDER,
    OPENAI_COMPATIBLE_PROVIDER,
    OPENROUTER_PROVIDER,
)

RETRYABLE_ERROR_CODES = frozenset(
    {
        "LLM_PROVIDER_RATE_LIMITED",
        "LLM_PROVIDER_TIMEOUT",
        "LLM_PROVIDER_UNAVAILABLE",
        "LLM_RATE_LIMITED",
        "LLM_TIMEOUT",
        "CHAT_GENERATION_TIMEOUT",
        "CHAT_GENERATION_EXPIRED",
        "CHAT_GENERATION_INTERRUPTED",
        "CHAT_GENERATION_ENQUEUE_FAILED",
    }
)


def safe_error_payload(*, code: str, message: str) -> dict[str, object]:
    return {
        "code": code,
        "message": message,
        "retryable": code in RETRYABLE_ERROR_CODES,
    }


def completed_payload(
    result: ChatAnswerResult,
    response_data: dict[str, Any],
    *,
    settings: Settings,
) -> dict[str, object]:
    return {
        "message_id": str(result.assistant_message.id),
        "session_id": str(result.session_id),
        "content": result.assistant_message.content,
        "citations": response_data["assistant_message"].get("citations", []),
        "provider": settings.llm_provider,
        "model": selected_model(settings),
        "usage": _usage_payload(result),
        "grounding_status": result.grounding_status.value,
        "retrieved_chunk_count": result.retrieved_chunk_count,
        "segments": response_data["assistant_message"].get("segments"),
        "suggestions": response_data["assistant_message"].get("suggestions"),
    }


def _usage_payload(result: ChatAnswerResult) -> dict[str, int | None] | None:
    prompt_tokens = result.assistant_message.prompt_tokens
    completion_tokens = result.assistant_message.completion_tokens
    if prompt_tokens is None and completion_tokens is None:
        return None
    total_tokens = (
        prompt_tokens + completion_tokens
        if prompt_tokens is not None and completion_tokens is not None
        else None
    )
    return {
        "prompt_tokens": prompt_tokens,
        "completion_tokens": completion_tokens,
        "total_tokens": total_tokens,
    }


def selected_model(settings: Settings) -> str | None:
    provider = settings.llm_provider
    model = ""
    if provider == OPENAI_COMPATIBLE_PROVIDER:
        model = settings.llm_model
    elif provider == AZURE_OPENAI_PROVIDER:
        model = settings.llm_azure_deployment
    elif provider == GEMINI_PROVIDER:
        model = settings.llm_gemini_model or settings.llm_model
    elif provider == ANTHROPIC_PROVIDER:
        model = settings.llm_anthropic_model or settings.llm_model
    elif provider == OLLAMA_PROVIDER:
        model = settings.llm_ollama_model or settings.llm_model
    elif provider == LM_STUDIO_PROVIDER:
        model = settings.llm_lm_studio_model or settings.llm_model
    elif provider == OPENROUTER_PROVIDER:
        model = settings.llm_openrouter_model or settings.llm_model
    return model.strip() or None
