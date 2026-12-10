"""Việc 10, simple path, off by default: (a) RAG_SIMPLE_PROMPT_SOURCES and
RAG_SIMPLE_CHUNKS_PER_DOCUMENT, (b) RAG_SIMPLE_RERANK_ENABLED, (c)
RAG_SIMPLE_RETRIEVE_PER_PART_ENABLED. Invented questions and chunks only."""

from __future__ import annotations

import asyncio
from dataclasses import replace
from types import SimpleNamespace
from uuid import UUID

import pytest

from app.core.config import Settings
from app.retrieval.models import HybridRetrievalHit
from app.services.grounded_answer_service import (
    GroundedAnswerService,
    _merge_by_rank,
    _simple_select_hits,
)
from tests.unit.test_grounded_answer_service import (
    FakeRetrievalService,
    chat_session,
    hit,
    make_service,
    retrieval_result,
    settings,
    user,
)

TWO_PARTS = "Phí gửi xe máy là bao nhiêu và hạn nộp báo cáo tuần là ngày nào?"


def _hit(n: int, document: int) -> HybridRetrievalHit:
    return replace(
        hit(f"chunk {n}"),
        chunk_id=UUID(int=1000 + n),
        document_id=UUID(int=document),
        hybrid_score=1.0 - n / 100,
    )


def test_the_defaults_are_todays_packing_and_the_flags_are_off() -> None:
    fields = Settings.model_fields
    assert fields["rag_simple_prompt_sources"].default == 5
    assert fields["rag_simple_chunks_per_document"].default == 2
    assert not fields["rag_simple_rerank_enabled"].default
    assert not fields["rag_simple_retrieve_per_part_enabled"].default


# (a) packing
HITS = tuple(_hit(n, document) for n, document in enumerate((1, 1, 1, 1, 2, 2, 3, 4, 5)))


def _documents(chosen: tuple[HybridRetrievalHit, ...]) -> list[int]:
    return [h.document_id.int for h in chosen]


def test_default_packing_is_five_sources_two_per_document() -> None:
    assert _documents(_simple_select_hits(HITS)) == [1, 1, 2, 2, 3]


def test_six_sources_three_per_document() -> None:
    chosen = _simple_select_hits(HITS, sources=6, per_document=3)
    assert _documents(chosen) == [1, 1, 1, 2, 2, 3]


def test_per_document_3_still_allows_three() -> None:
    chosen = _simple_select_hits(HITS, selection="per_document_3", per_document=2)
    assert _documents(chosen) == [1, 1, 1, 2, 2]


# (b) rerank
class ReverseReranker:
    def __init__(self, fail: bool = False) -> None:
        self.fail, self.calls = fail, []

    async def rerank(self, *, query: str, hits, top_k: int):
        self.calls.append((query, len(hits), top_k))
        if self.fail:
            raise RuntimeError("model down")
        return tuple(reversed(hits))[:top_k]


def _rerank(reranker: ReverseReranker, hits: tuple[HybridRetrievalHit, ...]):
    owner = SimpleNamespace(
        settings=settings(rag_simple_rerank_candidates=2), retrieval_reranker=reranker
    )
    return asyncio.run(GroundedAnswerService._simple_rerank(owner, hits, question="Câu hỏi?"))


def test_rerank_reorders_only_the_candidates_and_keeps_the_rest() -> None:
    hits = HITS[:4]
    assert _rerank(ReverseReranker(), hits) == (hits[1], hits[0], hits[2], hits[3])


def test_a_failing_reranker_keeps_the_retrieval_order() -> None:
    assert _rerank(ReverseReranker(fail=True), HITS[:4]) == HITS[:4]


# (c) per-part retrieval
def test_merge_by_rank_takes_each_lists_first_then_seconds_once_each() -> None:
    a1, a2, a3, b1, b2 = (_hit(n, 1) for n in range(5))
    assert _merge_by_rank([(a1, a2, a3), (b1, a2, b2)]) == (a1, b1, a2, a3, b2)


def _parts(question: str, *results) -> tuple[tuple[HybridRetrievalHit, ...], FakeRetrievalService]:
    retrieval = FakeRetrievalService(tuple(results))
    owner = SimpleNamespace(
        settings=settings(), retrieval_reranker=None, hybrid_retrieval_service=retrieval
    )
    merged = asyncio.run(
        GroundedAnswerService._simple_retrieve_parts(
            owner, HITS[:2], question=question, current_user=user()
        )
    )
    return merged, retrieval


def test_each_need_is_retrieved_alone_for_the_same_user() -> None:
    parking, report = retrieval_result(_hit(20, 7)), retrieval_result(_hit(30, 8))
    merged, retrieval = _parts(TWO_PARTS, parking, report)
    assert retrieval.queries == ["Phí gửi xe máy là bao nhiêu", "hạn nộp báo cáo tuần là ngày nào"]
    assert all(u.id == user().id for u in retrieval.users)  # each retrieval permission-scoped
    assert [h.chunk_id.int for h in merged] == [1000, 1020, 1030, 1001]


def test_one_need_retrieves_nothing_more_and_a_failed_need_is_left_out() -> None:
    merged, retrieval = _parts("Phí gửi xe máy là bao nhiêu?", retrieval_result(_hit(20, 7)))
    assert retrieval.calls == 0 and merged == HITS[:2]
    merged, _ = _parts(TWO_PARTS, RuntimeError("down"), retrieval_result(_hit(30, 8)))
    assert [h.chunk_id.int for h in merged] == [1000, 1030, 1001]


# The flags reach the simple path.
def _answer(reranker: ReverseReranker | None = None, **flags) -> FakeRetrievalService:
    retrieval = FakeRetrievalService(retrieval_result(*HITS[:2]))  # the helper asks for 2
    service, *_ = make_service(
        retrieval=retrieval,
        settings_obj=settings(rag_answer_mode="simple", **flags),
        retrieval_reranker=reranker,
    )
    asyncio.run(
        service.answer_question(
            current_user=user(), session_id=chat_session().id, question=TWO_PARTS
        )
    )
    return retrieval


@pytest.mark.parametrize("on", [False, True])
def test_the_simple_path_retrieves_per_part_only_with_its_flag(on: bool) -> None:
    retrieval = _answer(rag_simple_retrieve_per_part_enabled=on)
    assert retrieval.calls == (3 if on else 1)


@pytest.mark.parametrize("on", [False, True])
def test_the_simple_path_reranks_only_with_its_flag(on: bool) -> None:
    reranker = ReverseReranker()
    _answer(reranker, rag_simple_rerank_enabled=on)
    assert bool(reranker.calls) is on
