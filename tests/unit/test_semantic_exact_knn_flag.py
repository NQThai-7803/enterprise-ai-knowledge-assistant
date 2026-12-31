"""RAG_SEMANTIC_EXACT_PERMITTED_KNN_ENABLED: default, env name and wiring into the repository."""

from __future__ import annotations

import asyncio
from types import SimpleNamespace
from typing import Any
from uuid import UUID

import pytest
from sqlalchemy.dialects import postgresql

from app.core.config import Settings
from app.models import User, UserRole
from app.retrieval.semantic_repository import (
    SemanticRetrievalRepository,
    _exact_permitted_knn_statement,
)
from app.retrieval.semantic_service import SemanticRetrievalService


class _NoEmbedding:
    dimensions = 384
    model_name = "unused"


def _service(settings: Settings) -> SemanticRetrievalService:
    return SemanticRetrievalService(
        settings=settings, embedding_provider=_NoEmbedding(), session_provider=lambda: None
    )


def test_flag_defaults_to_exact_knn(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("RAG_SEMANTIC_EXACT_PERMITTED_KNN_ENABLED", raising=False)
    settings = Settings(_env_file=None)

    assert settings.rag_semantic_exact_permitted_knn_enabled is True
    assert _service(settings).repository.exact_permitted_knn is True
    assert SemanticRetrievalRepository().exact_permitted_knn is True


def test_flag_can_be_turned_off_for_rollback(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("RAG_SEMANTIC_EXACT_PERMITTED_KNN_ENABLED", "false")
    settings = Settings(_env_file=None)

    assert settings.rag_semantic_exact_permitted_knn_enabled is False
    assert _service(settings).repository.exact_permitted_knn is False


def test_injected_repository_is_kept() -> None:
    repository = SemanticRetrievalRepository()
    service = SemanticRetrievalService(
        settings=Settings(_env_file=None, rag_semantic_exact_permitted_knn_enabled=False),
        embedding_provider=_NoEmbedding(),
        session_provider=lambda: None,
        repository=repository,
    )

    assert service.repository is repository


def test_exact_statement_fences_the_permission_subquery() -> None:
    user = User(role=UserRole.ADMIN)
    statement = _exact_permitted_knn_statement(
        vector=[0.0] * 384, current_user=user, top_k=5, max_cosine_distance=1.0
    )
    sql = str(statement.compile(dialect=postgresql.dialect()))

    inner, outer = sql.split(") AS permitted_chunks", 1)
    assert "OFFSET" in inner
    assert "ORDER BY" not in inner
    assert "ORDER BY permitted_chunks.cosine_distance ASC" in outer
    assert "LIMIT" in outer


def test_a_retrieval_limited_to_documents_is_exact_after_a_rollback_too() -> None:
    """HNSW takes its candidates before the filters, so it could miss the few chunks asked for."""
    statements = []

    class Session:
        async def execute(self, statement: Any) -> Any:
            statements.append(str(statement.compile(dialect=postgresql.dialect())))
            return SimpleNamespace(all=list)

    some = frozenset({UUID(int=1)})
    for limits in ({}, {"document_ids": some}, {"excluded_document_ids": some}):
        asyncio.run(
            SemanticRetrievalRepository(exact_permitted_knn=False).search_permitted_chunks(
                Session(), query_vector=[0.0] * 384, current_user=User(role=UserRole.ADMIN),
                top_k=5, min_relevance_score=0.0, **limits,
            )
        )  # fmt: skip
    assert ["permitted_chunks" in sql for sql in statements] == [False, True, True]
    assert ["NOT IN" in sql for sql in statements] == [False, False, True]
