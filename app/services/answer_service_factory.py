"""The grounded answer service as the API and the chat worker build it (BR-17: one recipe)."""

from __future__ import annotations

from typing import Any

from app.core.config import Settings
from app.db.session import async_session_factory
from app.document_processing.tokenization import TiktokenTokenCounter
from app.retrieval.base import HybridRetrievalService
from app.retrieval.reranker_factory import create_retrieval_reranker
from app.services.grounded_answer_service import GroundedAnswerService
from app.web_search.service import WebSearchService


def create_grounded_answer_service(
    *,
    settings: Settings,
    llm_provider_manager: Any,
    web_search_provider_manager: Any,
    hybrid_retrieval_service: HybridRetrievalService,
) -> GroundedAnswerService:
    return GroundedAnswerService(
        settings=settings,
        session_provider=async_session_factory,
        hybrid_retrieval_service=hybrid_retrieval_service,
        retrieval_reranker=(
            create_retrieval_reranker(settings) if settings.reranker_enabled else None
        ),
        llm_provider_factory=llm_provider_manager.get_provider,
        close_llm_provider_after_generate=False,
        token_counter=TiktokenTokenCounter(settings.tokenizer_encoding_name),
        web_search_service=WebSearchService(
            settings=settings,
            provider_factory=web_search_provider_manager.get_provider,
        ),
    )
