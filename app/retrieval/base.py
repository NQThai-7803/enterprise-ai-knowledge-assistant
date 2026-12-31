from __future__ import annotations

from typing import Protocol, runtime_checkable
from uuid import UUID

from app.models import User
from app.retrieval.models import HybridRetrievalResult, KeywordRetrievalResult, RetrievalResult


@runtime_checkable
class RetrievalService(Protocol):
    async def retrieve(
        self,
        *,
        query: str,
        current_user: User,
        top_k: int | None = None,
        min_relevance_score: float | None = None,
        document_ids: frozenset[UUID] | None = None,
        excluded_document_ids: frozenset[UUID] = frozenset(),
    ) -> RetrievalResult: ...


@runtime_checkable
class KeywordRetrievalService(Protocol):
    async def retrieve(
        self,
        *,
        query: str,
        current_user: User,
        top_k: int | None = None,
        min_keyword_rank: float | None = None,
        document_ids: frozenset[UUID] | None = None,
        excluded_document_ids: frozenset[UUID] = frozenset(),
    ) -> KeywordRetrievalResult: ...


@runtime_checkable
class HybridRetrievalService(Protocol):
    async def retrieve(
        self,
        *,
        query: str,
        current_user: User,
        top_k: int | None = None,
        document_ids: frozenset[UUID] | None = None,
        excluded_document_ids: frozenset[UUID] = frozenset(),
    ) -> HybridRetrievalResult: ...
