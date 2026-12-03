"""RAG_SIMPLE_PER_PART_ENABLED (DEC-047 item 2): parts of a question, retrieval per part, the
listed parts and the one retry for a part no claim answers. Invented questions and sources."""

from __future__ import annotations

import asyncio
from dataclasses import replace
from types import SimpleNamespace
from typing import Any
from uuid import UUID

import pytest

from app.chat.models import GroundingStatus
from app.chat.prompt_builder import build_simple_grounded_prompt
from app.citations.models import PromptSourceRegistry
from app.observability.metrics import GLOBAL_METRICS
from app.retrieval.subclaims import question_parts
from tests.unit.test_grounded_answer_service import (
    FakeRetrievalService,
    SequentialFakeLLMProvider,
    chat_session,
    hit,
    make_service,
    retrieval_result,
    settings,
    user,
)
from tests.unit.test_simple_answer_mode import StrictCitationValidation, _generation

QUESTION = "Kho mo cua luc may gio? Bai do xe nam o dau?"
SOURCE = "Noi quy kho hang. Kho mo cua luc 7 gio sang. Bai do xe nam o tang ham B2."
BOTH = "Kho mo cua luc 7 gio sang [SOURCE_1]. Bai do xe nam o tang ham B2 [SOURCE_1]."
FIRST = "Kho mo cua luc 7 gio sang [SOURCE_1]."
ON = {"rag_simple_per_part_enabled": True, "rag_simple_claim_relevance_enabled": False}


@pytest.fixture(autouse=True)
def _clean_counters() -> Any:
    GLOBAL_METRICS.reset()
    yield
    GLOBAL_METRICS.reset()


class _ByTopic:
    """A text about the warehouse is (1, 0), any other (0, 1)."""

    @staticmethod
    def _vector(text: str) -> Any:
        return SimpleNamespace(values=(1.0, 0.0) if "kho" in text.lower() else (0.0, 1.0))

    def embed_query(self, text: str) -> Any:
        return self._vector(text)

    def embed_passages(self, texts: Any) -> Any:
        return SimpleNamespace(vectors=[self._vector(t) for t in texts])


def _source(doc: int, text: str) -> Any:
    return replace(hit(text), chunk_id=UUID(int=100 + doc), document_id=UUID(int=doc))


def _ask(*contents: str, results: tuple = (), **flags: Any) -> tuple:
    llm = SequentialFakeLLMProvider(*(_generation(c) for c in contents))
    retrieval = FakeRetrievalService(results or (retrieval_result(_source(1, SOURCE)),) * 3)
    retrieval.semantic_retrieval_service = SimpleNamespace(embedding_provider=_ByTopic())
    service, _, _, _, resolved_llm, _, _ = make_service(
        retrieval=retrieval,
        llm=llm,
        citation_validation=StrictCitationValidation(),
        settings_obj=settings(rag_answer_mode="simple", **flags),
    )
    result = asyncio.run(
        service.answer_question(
            current_user=user(), session_id=chat_session().id, question=QUESTION
        )
    )
    return result, resolved_llm, retrieval


def test_a_run_of_questions_has_one_part_each() -> None:
    assert question_parts(QUESTION) == ("Kho mo cua luc may gio", "Bai do xe nam o dau")
    assert question_parts("Kho mo cua luc may gio?") == ()


def test_the_prompt_lists_the_parts() -> None:
    messages = build_simple_grounded_prompt(
        question=QUESTION,
        source_registry=PromptSourceRegistry(sources=()),
        no_answer_sentinel="__NO_ANSWER__",
        parts=question_parts(QUESTION),
    )
    assert "The question has 2 parts:\n1. Kho mo cua luc may gio\n2. Bai do xe nam o dau" in (
        messages[1].content
    )


def test_each_part_retrieves_and_keeps_its_best_chunk_first() -> None:
    results = (
        retrieval_result(*(_source(1 + i, f"Kho tai lieu {i}.") for i in range(2))),
        retrieval_result(_source(10, SOURCE)),
        retrieval_result(_source(11, "Bai do xe nam o tang ham B2.")),
    )
    _, llm, retrieval = _ask(BOTH, results=results, **ON)

    assert retrieval.queries == [QUESTION, "Kho mo cua luc may gio", "Bai do xe nam o dau"]
    prompt = llm.message_history[0][1].content
    assert prompt.index(SOURCE) < prompt.index("Kho tai lieu 0")
    assert "Bai do xe nam o tang ham B2." in prompt


def test_a_part_no_claim_answers_is_retried_once() -> None:
    result, llm, _ = _ask(FIRST, BOTH, **ON)

    assert result.grounding_status == GroundingStatus.ANSWERED and llm.calls == 2
    assert "tang ham B2" in result.assistant_message.content
    assert "Unanswered: Bai do xe nam o dau" in llm.message_history[1][1].content
    assert GLOBAL_METRICS.answer_branch_counts()["simple_part_retry"] == 1


def test_a_retry_that_answers_no_more_parts_keeps_the_first_answer() -> None:
    result, llm, _ = _ask(FIRST, "Kho mo cua luc 7 gio sang hang ngay [SOURCE_1].", **ON)
    assert llm.calls == 2 and result.assistant_message.content.startswith("Kho mo cua luc 7 gio")
    assert "hang ngay" not in result.assistant_message.content


def test_a_draft_that_names_the_missing_part_is_not_retried() -> None:
    draft = f"{FIRST} Chưa xác minh được từ tài liệu bạn được phép truy cập: bãi đỗ xe."
    result, llm, _ = _ask(draft, BOTH, **ON)
    assert result.grounding_status == GroundingStatus.ANSWERED and llm.calls == 1


def test_without_the_flag_one_retrieval_and_no_part_retry() -> None:
    result, llm, retrieval = _ask(FIRST, BOTH, rag_simple_claim_relevance_enabled=False)
    assert retrieval.queries == [QUESTION] and llm.calls == 1
    assert "The question has" not in llm.message_history[0][1].content
