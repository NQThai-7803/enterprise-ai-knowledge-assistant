from __future__ import annotations

import asyncio
import json
import logging
import re
from collections.abc import Coroutine
from dataclasses import replace
from datetime import UTC, datetime
from types import SimpleNamespace
from typing import Any
from uuid import UUID

import pytest

import app.services.grounded_answer_service as grounded_answer_module
from app.chat.models import GroundingStatus
from app.citations.models import PromptSource, PromptSourceRegistry
from app.core.config import Settings
from app.core.exceptions import (
    ChatRetrievalFailedError,
    ChatSessionNotFoundError,
    CitationValidationFailedApplicationError,
    LLMProviderTimeoutStandardApplicationError,
    LLMTimeoutApplicationError,
)
from app.llm.errors import LLMError, LLMFailureCode
from app.llm.models import LLMGenerationResult
from app.models import (
    AuditLog,
    ChatMessage,
    ChatMessageRole,
    ChatSession,
    CitationSourceType,
    User,
    UserRole,
)
from app.observability.metrics import ANSWER_BRANCHES, GLOBAL_METRICS
from app.repositories.chat_message_repository import ConversationMemoryMessageRow
from app.retrieval import question_analysis
from app.retrieval.errors import RetrievalError, RetrievalFailureCode
from app.retrieval.models import HybridRetrievalHit, HybridRetrievalResult
from app.services.grounded_answer_service import (
    GroundedAnswerService,
    _focused_retry_requirements,
    _numeric_answer_missing_source_unit,
    _person_name_sequences_near_terms,
    _preserve_reranked_hit_order,
    _rank_hits_for_prompt,
    _refusal_names_what_the_answer_omits,
    _retry_abandons_validated_answer,
    _role_terms_for_prompt_question,
    _short_explicit_topic_phrases,
    _shortest_source_clause_for_groups,
    _structured_claim_missing_bound_overtime_rate,
    _structured_claim_missing_on_call_time_relation,
)
from app.web_search.errors import WebSearchError, WebSearchFailureCode
from app.web_search.models import WebSearchResult, WebSearchResults


def run_async(coro: Coroutine[Any, Any, None]) -> None:
    asyncio.run(coro)


SIMPLE_FLAGS = (
    "rag_simple_absence_sentences_enabled",
    "rag_simple_short_prompt_enabled",
    "rag_simple_relaxed_rules_enabled",
    "rag_simple_claim_relevance_enabled",
    "rag_simple_question_list_segments_enabled",
)


def settings(**overrides: object) -> Settings:
    defaults: dict[str, object] = {
        "llm_enabled": True,
        "llm_base_url": "http://localhost:11434/v1",
        "llm_model": "fake-model",
        "llm_retry_backoff_seconds": 0.0,
        "chat_context_max_tokens": 1000,
        "chat_retrieval_top_k": 2,
        "chat_history_max_messages": 2,
        "chat_history_max_tokens": 200,
        "citation_max_sources_per_answer": 2,
        # These tests cover the legacy pipeline, DEC-040's rollback path; simple mode and its
        # s1-s3 flags (the default since DEC-040) are turned on by the tests that measure them.
        "rag_answer_mode": "legacy",
        **dict.fromkeys(SIMPLE_FLAGS, False),
        # On by default since DEC-050, but its lookup needs the database: test_version_aware_answers
        # turns it on with stubbed facts, tests/integration/test_document_version_facts reads them.
        "rag_version_aware_enabled": False,
    }
    defaults.update(overrides)
    return Settings(_env_file=None, **defaults)


def user() -> User:
    return User(
        id=UUID("00000000-0000-0000-0000-000000000001"),
        email="chat@example.com",
        full_name="Chat User",
        hashed_password="not-used",
        role=UserRole.STAFF,
        is_active=True,
    )


def chat_session() -> ChatSession:
    return ChatSession(
        id=UUID("00000000-0000-0000-0000-000000000010"),
        user_id=user().id,
        title="Session",
        is_archived=False,
        created_at=datetime.now(UTC),
        updated_at=datetime.now(UTC),
    )


def hit(text: str = "allowed context") -> HybridRetrievalHit:
    return HybridRetrievalHit(
        chunk_id=UUID("00000000-0000-0000-0000-000000000101"),
        document_id=UUID("00000000-0000-0000-0000-000000000201"),
        document_title="Document",
        chunk_index=0,
        text=text,
        page_numbers=(1,),
        start_page=1,
        end_page=1,
        token_count=2,
        hybrid_score=1.0,
        semantic_score=0.9,
        semantic_rank=1,
        keyword_score=None,
        keyword_rank=None,
        matched_by=("semantic",),
    )


def memory_row(index: int, role: ChatMessageRole, content: str) -> ConversationMemoryMessageRow:
    return ConversationMemoryMessageRow(
        id=UUID(f"00000000-0000-0000-0000-{index:012d}"),
        role=role,
        content=content,
        created_at=datetime(2026, 1, 1, tzinfo=UTC),
    )


def retrieval_result(*hits: HybridRetrievalHit) -> HybridRetrievalResult:
    return HybridRetrievalResult(
        hits=hits,
        hit_count=len(hits),
        requested_top_k=2,
        semantic_candidate_count=len(hits),
        keyword_candidate_count=0,
        fused_candidate_count=len(hits),
        rrf_k=60,
        semantic_weight=1.0,
        keyword_weight=1.0,
    )


class FakeCounter:
    def __init__(self, *, huge: bool = False) -> None:
        self.huge = huge

    def count(self, text: str) -> int:
        if self.huge and ("CONTEXT ITEM" in text or "SOURCE_" in text):
            return 10_000
        return len(text.split())

    def encode(self, text: str) -> tuple[int, ...]:
        return tuple(range(self.count(text)))

    def decode(self, tokens) -> str:  # noqa: ANN001
        return " ".join("x" for _ in tokens)


class FakeSession:
    def __init__(self) -> None:
        self.commits = 0
        self.rollbacks = 0
        self.added: list[object] = []

    def add(self, instance: object) -> None:
        self.added.append(instance)

    async def commit(self) -> None:
        self.commits += 1

    async def rollback(self) -> None:
        self.rollbacks += 1


class FakeSessionProvider:
    def __init__(self) -> None:
        self.sessions: list[FakeSession] = []

    def __call__(self):  # noqa: ANN204
        provider = self

        class Context:
            async def __aenter__(self) -> FakeSession:
                session = FakeSession()
                provider.sessions.append(session)
                return session

            async def __aexit__(self, exc_type, exc, traceback) -> None:  # noqa: ANN001
                return None

        return Context()


class FakeSessionRepository:
    def __init__(self, *, owned: bool = True, owned_for_update: bool = True) -> None:
        self.session = chat_session()
        self.owned = owned
        self.owned_for_update = owned_for_update
        self.get_calls = 0
        self.lock_calls = 0
        self.touched_at: datetime | None = None

    async def get_owned_by_id(self, session: object, *, session_id: UUID, owner_user_id: UUID):
        self.get_calls += 1
        return self.session if self.owned else None

    async def get_owned_by_id_for_update(
        self, session: object, *, session_id: UUID, owner_user_id: UUID
    ):
        self.lock_calls += 1
        return self.session if self.owned_for_update else None

    async def touch_updated_at(self, chat_session: ChatSession, *, updated_at: datetime) -> None:
        self.touched_at = updated_at
        chat_session.updated_at = updated_at


class FakeMessageRepository:
    def __init__(self, history: tuple[ConversationMemoryMessageRow, ...] = ()) -> None:
        self.history = history
        self.history_calls = 0
        self.memory_calls = 0
        self.memory_call_args: list[dict[str, object]] = []

    async def list_recent_visible_owned_messages(
        self, session: object, *, session_id: UUID, owner_user_id: UUID, limit: int
    ):
        self.history_calls += 1
        return ()

    async def list_owned_messages_for_memory(
        self, session: object, *, session_id: UUID, owner_user_id: UUID
    ):
        self.memory_calls += 1
        self.memory_call_args.append(
            {
                "session": session,
                "session_id": session_id,
                "owner_user_id": owner_user_id,
            }
        )
        return self.history


class FakeRetrievalService:
    def __init__(
        self,
        result: HybridRetrievalResult | Exception | tuple[HybridRetrievalResult, ...],
    ) -> None:
        self.results = result if isinstance(result, tuple) else (result,)
        self.calls = 0
        self.users: list[User] = []
        self.queries: list[str] = []
        self.top_ks: list[int | None] = []

    async def retrieve(self, *, query: str, current_user: User, top_k: int | None = None):
        self.calls += 1
        self.users.append(current_user)
        self.queries.append(query)
        self.top_ks.append(top_k)
        index = min(self.calls - 1, len(self.results) - 1)
        result = self.results[index]
        if isinstance(result, Exception):
            raise result
        return result


class FakeLLMProvider:
    def __init__(self, result: LLMGenerationResult | Exception) -> None:
        self.result = result
        self.calls = 0
        self.messages = None

    async def generate(self, *, messages, temperature: float, max_output_tokens: int):  # noqa: ANN001
        self.calls += 1
        self.messages = messages
        if isinstance(self.result, Exception):
            raise self.result
        return self.result


class SequentialFakeLLMProvider(FakeLLMProvider):
    def __init__(self, *results: LLMGenerationResult | Exception) -> None:
        if not results:
            raise ValueError("at least one result is required")
        super().__init__(results[0])
        self.results = results
        self.message_history: list[object] = []

    async def generate(self, *, messages, temperature: float, max_output_tokens: int):  # noqa: ANN001
        self.calls += 1
        self.messages = messages
        self.message_history.append(messages)
        result = self.results[min(self.calls - 1, len(self.results) - 1)]
        if isinstance(result, Exception):
            raise result
        return result


class SlowCancellableLLMProvider(FakeLLMProvider):
    def __init__(self) -> None:
        super().__init__(
            LLMGenerationResult(
                content='{"answer":"Grounded answer","citations":["SOURCE_1"]}',
                model="fake",
                finish_reason="stop",
                prompt_tokens=11,
                completion_tokens=5,
                response_time_ms=123,
            )
        )
        self.started = asyncio.Event()
        self.cancelled = False

    async def generate(self, *, messages, temperature: float, max_output_tokens: int):  # noqa: ANN001
        self.calls += 1
        self.messages = messages
        self.started.set()
        try:
            await asyncio.sleep(60)
        except asyncio.CancelledError:
            self.cancelled = True
            raise
        return self.result


class FakeMessageService:
    def __init__(self) -> None:
        self.calls: list[dict[str, object]] = []

    async def append_message(self, session: object, *, chat_session: ChatSession, **kwargs):
        self.calls.append(kwargs)
        return ChatMessage(
            id=UUID(f"00000000-0000-0000-0000-{len(self.calls):012d}"),
            session_id=chat_session.id,
            role=kwargs["role"],
            content=kwargs["content"],
            retrieval_query=kwargs["retrieval_query"],
            response_time_ms=kwargs["response_time_ms"],
            prompt_tokens=kwargs["prompt_tokens"],
            completion_tokens=kwargs["completion_tokens"],
            created_at=kwargs["created_at"],
            grounding_status=kwargs.get("grounding_status"),
            segments=kwargs.get("segments"),
            suggestions=kwargs.get("suggestions"),
        )


class FakeCitationValidationService:
    def __init__(self, *, citations: tuple[object, ...] | None = None) -> None:
        self.calls = 0
        self.citations = (
            citations if citations is not None else (SimpleNamespace(citation_order=1),)
        )
        self.answers: list[str] = []

    async def validate_and_map(self, *, answer: str, source_registry, current_user: User):  # noqa: ANN001
        self.calls += 1
        self.answers.append(answer)
        marker_map: dict[str, str] = {}

        def replace_marker(match: re.Match[str]) -> str:
            marker = match.group(0)
            if marker not in marker_map:
                marker_map[marker] = f"[{len(marker_map) + 1}]"
            return marker_map[marker]

        return SimpleNamespace(
            answer=re.sub(r"\[SOURCE_[1-9][0-9]*\]", replace_marker, answer),
            citations=self.citations,
        )


class FakeCitationRepository:
    def __init__(self) -> None:
        self.calls: list[tuple[object, ...]] = []

    async def create_many(self, session: object, *, assistant_message: ChatMessage, citations):  # noqa: ANN001
        self.calls.append(tuple(citations))
        return tuple(citations)


class FakeWebSearchService:
    def __init__(self, result: WebSearchResults | Exception) -> None:
        self.result = result
        self.queries: list[str] = []

    async def search(self, *, query: str):
        self.queries.append(query)
        if isinstance(self.result, Exception):
            raise self.result
        return self.result


def web_result(text: str = "web context") -> WebSearchResult:
    return WebSearchResult(
        title="Microsoft Learn",
        url="https://learn.microsoft.com/en-us/azure/ai-services/",
        snippet=text,
        content=text,
        provider="mock",
        rank=1,
        score=1.0,
    )


def web_results(text: str = "web context") -> WebSearchResults:
    return WebSearchResults(
        query="question",
        provider="mock",
        results=(web_result(text),),
        requested_max_results=1,
    )


def make_service(
    *,
    session_repository: FakeSessionRepository | None = None,
    message_repository: FakeMessageRepository | None = None,
    retrieval: FakeRetrievalService | None = None,
    llm: FakeLLMProvider | None = None,
    counter: FakeCounter | None = None,
    citation_validation: FakeCitationValidationService | None = None,
    citation_repository: FakeCitationRepository | None = None,
    settings_obj: Settings | None = None,
    web_search_service: FakeWebSearchService | None = None,
    retrieval_reranker: Any | None = None,
) -> tuple[
    GroundedAnswerService,
    FakeSessionRepository,
    FakeMessageRepository,
    FakeRetrievalService,
    FakeLLMProvider,
    FakeMessageService,
    FakeCitationRepository,
]:
    resolved_retrieval = retrieval or FakeRetrievalService(retrieval_result(hit()))
    resolved_llm = llm or FakeLLMProvider(
        LLMGenerationResult(
            content='{"answer":"Grounded answer","citations":["SOURCE_1"]}',
            model="fake",
            finish_reason="stop",
            prompt_tokens=11,
            completion_tokens=5,
            response_time_ms=123,
        )
    )
    message_service = FakeMessageService()
    resolved_session_repository = session_repository or FakeSessionRepository()
    resolved_message_repository = message_repository or FakeMessageRepository()
    resolved_citation_repository = citation_repository or FakeCitationRepository()
    service = GroundedAnswerService(
        settings=settings_obj or settings(),
        session_provider=FakeSessionProvider(),
        hybrid_retrieval_service=resolved_retrieval,
        llm_provider_factory=lambda: resolved_llm,
        token_counter=counter or FakeCounter(),
        session_repository=resolved_session_repository,
        message_repository=resolved_message_repository,
        citation_repository=resolved_citation_repository,
        message_service=message_service,
        citation_validation_service=citation_validation or FakeCitationValidationService(),
        web_search_service=web_search_service,
        retrieval_reranker=retrieval_reranker,
    )
    return (
        service,
        resolved_session_repository,
        resolved_message_repository,
        resolved_retrieval,
        resolved_llm,
        message_service,
        resolved_citation_repository,
    )


def test_service_checks_ownership_before_retrieval() -> None:
    async def scenario() -> None:
        service, _, message_repo, retrieval, llm, message_service, _ = make_service(
            session_repository=FakeSessionRepository(owned=False)
        )
        with pytest.raises(ChatSessionNotFoundError):
            await service.answer_question(
                current_user=user(), session_id=chat_session().id, question="Question"
            )
        assert message_repo.memory_calls == 0
        assert retrieval.calls == 0
        assert llm.calls == 0
        assert message_service.calls == []

    run_async(scenario())


def test_service_calls_hybrid_retrieval_once_and_uses_current_user() -> None:
    async def scenario() -> None:
        service, _, _, retrieval, _, _, _ = make_service()
        await service.answer_question(
            current_user=user(), session_id=chat_session().id, question="Question"
        )
        assert retrieval.calls == 1
        assert [retrieved_user.id for retrieved_user in retrieval.users] == [user().id]

    run_async(scenario())


def test_context_dependent_question_uses_resolved_retrieval_query() -> None:
    async def scenario() -> None:
        message_repo = FakeMessageRepository(
            history=(
                memory_row(1, ChatMessageRole.USER, "Leave policy?"),
                memory_row(2, ChatMessageRole.ASSISTANT, "Employees get 12 annual leave days."),
            )
        )
        service, _, _, retrieval, _, _, _ = make_service(
            message_repository=message_repo,
            retrieval=FakeRetrievalService(retrieval_result(hit())),
        )

        await service.answer_question(
            current_user=user(),
            session_id=chat_session().id,
            question="If working 5 years then what?",
        )

        assert retrieval.queries == ["Leave policy - If working 5 years then what?"]
        assert "12 annual leave days" not in retrieval.queries[0]
        assert retrieval.top_ks == [2]
        assert message_repo.memory_call_args[0]["session_id"] == chat_session().id
        assert message_repo.memory_call_args[0]["owner_user_id"] == user().id

    run_async(scenario())


def test_current_question_hit_does_not_inherit_unrelated_ceo_history() -> None:
    async def scenario() -> None:
        message_repo = FakeMessageRepository(
            history=(
                memory_row(1, ChatMessageRole.USER, "CEO Nova Digital la ai?"),
                memory_row(2, ChatMessageRole.ASSISTANT, "Nguyen Anh Khoa la CEO."),
            )
        )
        service, _, _, retrieval, _, _, _ = make_service(message_repository=message_repo)

        await service.answer_question(
            current_user=user(),
            session_id=chat_session().id,
            question="Nguoi lao dong duoc nghi hang nam bao nhieu ngay?",
        )

        assert retrieval.queries == ["Nguoi lao dong duoc nghi hang nam bao nhieu ngay?"]

    run_async(scenario())


def test_entity_follow_up_prompt_uses_new_role_without_assistant_answer() -> None:
    async def scenario() -> None:
        message_repo = FakeMessageRepository(
            history=(
                memory_row(1, ChatMessageRole.USER, "CEO Nova Digital la ai?"),
                memory_row(2, ChatMessageRole.ASSISTANT, "Nguyen Anh Khoa [1]"),
            )
        )
        service, _, _, retrieval, llm, _, _ = make_service(
            message_repository=message_repo,
            retrieval=FakeRetrievalService(
                retrieval_result(hit("CTO source evidence for Nova Digital"))
            ),
        )

        await service.answer_question(
            current_user=user(),
            session_id=chat_session().id,
            question="Con CTO thi sao?",
        )

        assert retrieval.queries == ["CTO Nova Digital la ai?"]
        user_prompt = llm.messages[1].content
        assert "CTO Nova Digital la ai?" in user_prompt
        assert "CEO Nova Digital" not in user_prompt
        assert "Nguyen Anh Khoa" not in user_prompt

    run_async(scenario())


def test_policy_follow_up_uses_resolved_five_year_grounding_question() -> None:
    async def scenario() -> None:
        message_repo = FakeMessageRepository(
            history=(
                memory_row(1, ChatMessageRole.USER, "Nghi hang nam bao nhieu ngay?"),
                memory_row(2, ChatMessageRole.ASSISTANT, "12 ngay [1]"),
            )
        )
        service, _, _, retrieval, llm, _, _ = make_service(
            message_repository=message_repo,
            retrieval=FakeRetrievalService(retrieval_result(hit("5-year source evidence"))),
        )

        await service.answer_question(
            current_user=user(),
            session_id=chat_session().id,
            question="Con sau 5 nam thi sao?",
        )

        query = retrieval.queries[0]
        assert "Nghi hang nam" in query
        assert "5 nam" in query
        assert "12 ngay" not in query
        assert "bao nhieu" not in query
        assert "thay đổi như thế nào" in query
        user_prompt = llm.messages[1].content
        assert query in user_prompt
        assert "12 ngay" not in user_prompt

    run_async(scenario())


def test_generic_description_follow_up_preserves_short_explicit_topic_for_retrieval() -> None:
    assert _short_explicit_topic_phrases("salary review được quy định như thế nào?") == (
        "salary review",
    )
    assert _short_explicit_topic_phrases("How is salary review defined?") == ("salary review",)

    exact = hit("Chu kỳ salary review gồm đánh giá hiệu suất hàng năm.")
    generic = replace(
        hit("Phạm vi chính sách được quy định theo pháp luật."),
        chunk_id=UUID("00000000-0000-0000-0000-000000000102"),
    )
    ranked = _rank_hits_for_prompt(
        (generic, exact),
        question="salary review được quy định như thế nào?",
    )
    assert ranked[0].chunk_id == exact.chunk_id


def test_empty_conversation_memory_uses_current_question_for_retrieval() -> None:
    async def scenario() -> None:
        service, _, _, retrieval, _, _, _ = make_service()

        await service.answer_question(
            current_user=user(), session_id=chat_session().id, question="Current question"
        )

        assert retrieval.queries == ["Current question"]

    run_async(scenario())


def test_llm_prompt_excludes_assistant_history_and_contains_retrieved_context() -> None:
    async def scenario() -> None:
        message_repo = FakeMessageRepository(
            history=(
                memory_row(1, ChatMessageRole.USER, "Working policy?"),
                memory_row(2, ChatMessageRole.ASSISTANT, "08:00-17:00 schedule."),
            )
        )
        service, _, _, retrieval, llm, _, _ = make_service(message_repository=message_repo)

        await service.answer_question(
            current_user=user(),
            session_id=chat_session().id,
            question="Does it apply on Saturday?",
        )

        assert retrieval.queries == ["Does Working policy apply on Saturday?"]
        assert [message.role for message in llm.messages[:2]] == ["system", "user"]
        user_prompt = llm.messages[1].content
        assert "<conversation_history>\n</conversation_history>" in user_prompt
        assert "--- CONVERSATION MESSAGE" not in user_prompt
        assert "08:00-17:00 schedule." not in user_prompt
        assert "<retrieved_context>" in user_prompt
        assert "allowed context" in user_prompt
        assert "Does Working policy apply on Saturday?" in user_prompt
        assert "Working policy" not in llm.messages[0].content

    run_async(scenario())


def test_follow_up_after_no_answer_does_not_hallucinate_without_retrieved_context() -> None:
    async def scenario() -> None:
        message_repo = FakeMessageRepository(
            history=(
                memory_row(1, ChatMessageRole.USER, "Who is the CEO?"),
                memory_row(2, ChatMessageRole.ASSISTANT, "No answer available."),
            )
        )
        service, _, _, retrieval, llm, _, _ = make_service(
            message_repository=message_repo,
            retrieval=FakeRetrievalService(retrieval_result()),
        )

        result = await service.answer_question(
            current_user=user(),
            session_id=chat_session().id,
            question="Does he appear in another document?",
        )

        assert retrieval.queries == ["Does the CEO appear in another document?"]
        assert llm.calls == 0
        assert result.grounding_status == GroundingStatus.NO_ANSWER

    run_async(scenario())


def test_reason_question_without_causal_evidence_returns_no_answer_before_llm() -> None:
    async def scenario() -> None:
        llm = FakeLLMProvider(
            LLMGenerationResult(
                content='{"answer":"Unsupported reason","citations":["SOURCE_1"]}',
                model="fake",
                finish_reason="stop",
                prompt_tokens=1,
                completion_tokens=1,
                response_time_ms=1,
            )
        )
        service, _, _, retrieval, resolved_llm, _, _ = make_service(
            retrieval=FakeRetrievalService(retrieval_result(hit("Nguyen is listed as CEO."))),
            llm=llm,
        )

        result = await service.answer_question(
            current_user=user(),
            session_id=chat_session().id,
            question="Why was Nguyen chosen as CEO?",
        )

        assert retrieval.calls == 1
        assert resolved_llm.calls == 0
        assert result.grounding_status == GroundingStatus.NO_ANSWER

    run_async(scenario())


def test_person_role_candidate_prefers_previous_record_name() -> None:
    text = (
        "Alice Minh Nguyen - accountable for company results and operations\n"
        "Chief Executive Officer (CEO)\n"
        "Bob Thu Tran - accountable for technology platforms\n"
        "Chief Technology Officer (CTO)\n"
    )

    assert _person_name_sequences_near_terms(text, ("CEO",)) == ("Alice Minh Nguyen",)
    assert _person_name_sequences_near_terms(text, ("CTO",)) == ("Bob Thu Tran",)


def test_person_role_candidate_does_not_cross_truncated_record_boundary() -> None:
    truncated = (
        "business results and operations\n"
        "Chief Executive Officer (CEO)\n"
        "overall\n\n"
        "Bob Thu Tran - accountable for technology platforms\n"
        "Chief Technology Officer (CTO)\n"
    )
    complete = (
        "Alice Minh Nguyen - accountable for business results\n"
        "Chief Executive Officer (CEO)\n"
        "overall\n\n" + truncated.split("\n\n", 1)[1]
    )

    assert _person_name_sequences_near_terms(truncated, ("CEO",)) == ()
    assert _person_name_sequences_near_terms(complete, ("CEO",)) == ("Alice Minh Nguyen",)
    assert _person_name_sequences_near_terms(truncated, ("CTO",)) == ("Bob Thu Tran",)
    assert _person_name_sequences_near_terms(complete, ("CFO",)) == ()
    assert _person_name_sequences_near_terms(truncated.replace("\n\n", "\n"), ("CEO",)) == ()

    for delimiter in ("|", ":"):
        adjacent_record = (
            "Chief Executive Officer (CEO)\n"
            f"Bob Thu Tran {delimiter} Chief Technology Officer (CTO)"
        )
        assert _person_name_sequences_near_terms(adjacent_record, ("CEO",)) == ()
        assert _person_name_sequences_near_terms(adjacent_record, ("CTO",)) == ("Bob Thu Tran",)

    truncated_hit = hit(truncated)
    complete_hit = replace(
        hit(complete),
        chunk_id=UUID("00000000-0000-0000-0000-000000000120"),
        chunk_index=8,
    )
    ranked = _rank_hits_for_prompt(
        (truncated_hit, complete_hit),
        question="Who is the CEO?",
    )
    assert ranked[0].chunk_id == complete_hit.chunk_id


def test_descriptive_person_role_question_extracts_subject_role_terms() -> None:
    assert _role_terms_for_prompt_question(
        "Người phụ trách công nghệ của Nova Digital tên gì?"
    ) == ("cong nghe",)


def test_prompt_reranking_prefers_descriptive_role_person_record() -> None:
    topical = hit(
        "Tên tài liệu Công nghệ Nova Digital. Người phê duyệt Nguyễn Anh Khoa - Tổng Giám đốc."
    )
    direct = replace(
        hit("Lê Thu Hà - phụ trách kỹ thuật và nền tảng. Giám đốc Công nghệ (CTO)."),
        chunk_id=UUID("00000000-0000-0000-0000-000000000119"),
        document_id=UUID("00000000-0000-0000-0000-000000000219"),
        chunk_index=9,
    )

    ranked = _rank_hits_for_prompt(
        (topical, direct),
        question="Người phụ trách công nghệ của Nova Digital tên gì?",
    )

    assert ranked[0].chunk_id == direct.chunk_id


def test_person_role_extraction_ignores_committee_name_false_positive() -> None:
    text = "Hoi dong Kien truc Cong nghe\nCTO chu tri va phe duyet nguyen tac kien truc cong nghe."

    assert _person_name_sequences_near_terms(text, ("CTO",)) == ()


def test_prompt_reranking_keeps_numeric_condition_hit_first() -> None:
    topic_only_hit = replace(
        hit(
            "Nguoi lao dong lam viec trong dieu kien binh thuong duoc nghi hang nam "
            "va cac quy dinh ve ngay nghi hang nam thay doi theo chinh sach."
        ),
        chunk_id=UUID("00000000-0000-0000-0000-000000000111"),
        chunk_index=4,
    )
    conditioned_hit = replace(
        hit(
            "Cu du 05 nam lam viec cho cung mot nguoi su dung lao dong thi so ngay "
            "nghi hang nam duoc tang them 01 ngay."
        ),
        chunk_id=UUID("00000000-0000-0000-0000-000000000112"),
        chunk_index=5,
    )

    ranked = _rank_hits_for_prompt(
        (topic_only_hit, conditioned_hit),
        question="Nghi hang nam sau 5 nam thay doi nhu the nao?",
    )

    assert ranked[0].chunk_index == 5


def test_prompt_reranking_prefers_concrete_control_for_ascii_security_question() -> None:
    generic_remote_hit = replace(
        hit(
            "Nhan vien hybrid duoc lam o nha toi da 02 ngay/tuan, tuy vi tri va "
            "phe duyet cua quan ly."
        ),
        chunk_id=UUID("00000000-0000-0000-0000-000000000117"),
        chunk_index=6,
    )
    concrete_security_hit = replace(
        hit(
            "Lam viec tu xa phai co ket noi an toan va khong de nguoi khong co "
            "tham quyen tiep can man hinh, tai lieu hoac cuoc hop."
        ),
        chunk_id=UUID("00000000-0000-0000-0000-000000000118"),
        chunk_index=7,
    )

    ranked = _rank_hits_for_prompt(
        (generic_remote_hit, concrete_security_hit),
        question="Nhan vien hybrid can tuan thu bao mat nao khi lam o nha?",
    )

    assert ranked[0].chunk_index == 7


@pytest.mark.parametrize(
    ("question", "direct_text"),
    (
        (
            "Toi copy source code cong ty len GitHub ca nhan de lam o nha duoc khong?",
            "Ma nguon phai luu trong kho ma nguon duoc Cong ty phe duyet; "
            "khong dua len repository ca nhan.",
        ),
        (
            "Co duoc gui file cong viec sang Gmail ca nhan khong?",
            "Cam gui du lieu, file hoac tai lieu cong viec sang email ca nhan.",
        ),
        (
            "Toi co the paste source code noi bo vao ChatGPT/public AI de hoi loi khong?",
            "Khong nhap ma nguon doc quyen vao dich vu AI cong cong hoac public AI.",
        ),
        (
            "AI tao ra ket qua roi thi co duoc dung thang lam bang chung test khong?",
            "Ket qua AI phai duoc con nguoi kiem chung va khong duoc dung thang "
            "lam bang chung test.",
        ),
        (
            "Neu nghi tai khoan bi lo thi phai bao ai?",
            "Bao ngay cho Service Desk va Security Operations khi nghi ngo lo "
            "thong tin xac thuc hoac co dang nhap bat thuong.",
        ),
    ),
)
def test_prompt_reranking_prefers_direct_sensitive_policy_rule(
    question: str,
    direct_text: str,
) -> None:
    generic = hit("Cong ty quan ly nhan su, lich lam viec va phe duyet tren he thong HRM.")
    direct = replace(
        hit(direct_text),
        chunk_id=UUID("00000000-0000-0000-0000-000000000120"),
        document_id=UUID("00000000-0000-0000-0000-000000000220"),
        chunk_index=8,
    )

    ranked = _rank_hits_for_prompt((generic, direct), question=question)

    assert ranked[0].chunk_id == direct.chunk_id


def test_prompt_reranking_prefers_distinct_product_name_over_generic_usage_terms() -> None:
    generic_usage_hit = replace(
        hit(
            "Chinh sach lam viec duoc ap dung tu nam 2026 va dung cho cac quy trinh "
            "lam viec noi bo."
        ),
        chunk_id=UUID("00000000-0000-0000-0000-000000000113"),
        chunk_index=1,
    )
    product_hit = replace(
        hit(
            "AtlasSearch\nVai tro: Tro ly tim kiem tri thuc noi bo. Mo ta: tra cuu "
            "tai lieu co trich dan va kiem tra phan quyen."
        ),
        chunk_id=UUID("00000000-0000-0000-0000-000000000114"),
        chunk_index=2,
    )

    ranked = _rank_hits_for_prompt(
        (generic_usage_hit, product_hit),
        question="AtlasSearch dung de lam gi?",
    )

    assert ranked[0].chunk_index == 2


def test_prompt_reranking_prefers_requested_role_over_proposed_person_role() -> None:
    proposed_person_role_hit = replace(
        hit("Le Thu Ha - Chief Technology Officer (CTO) of Example Digital."),
        chunk_id=UUID("00000000-0000-0000-0000-000000000115"),
        chunk_index=3,
    )
    requested_role_hit = replace(
        hit("Nguyen Anh Khoa - Chief Executive Officer (CEO) of Example Digital."),
        chunk_id=UUID("00000000-0000-0000-0000-000000000116"),
        chunk_index=4,
    )

    ranked = _rank_hits_for_prompt(
        (proposed_person_role_hit, requested_role_hit),
        question="CEO Example Digital la Le Thu Ha dung khong?",
    )

    assert ranked[0].chunk_index == 4


def test_product_purpose_no_answer_retries_on_distinct_product_evidence() -> None:
    async def scenario() -> None:
        llm = SequentialFakeLLMProvider(
            LLMGenerationResult(
                content="__NO_ANSWER__",
                model="fake",
                finish_reason="stop",
                prompt_tokens=1,
                completion_tokens=1,
                response_time_ms=1,
            ),
            LLMGenerationResult(
                content=(
                    '{"answer":"AtlasSearch is an internal knowledge search assistant.",'
                    '"citations":["SOURCE_1"]}'
                ),
                model="fake",
                finish_reason="stop",
                prompt_tokens=1,
                completion_tokens=1,
                response_time_ms=1,
            ),
        )
        service, _, _, _, resolved_llm, _, _ = make_service(
            retrieval=FakeRetrievalService(
                retrieval_result(
                    hit(
                        "AtlasSearch\nRole: internal knowledge search assistant. "
                        "Description: retrieves governed documents with citations."
                    )
                )
            ),
            llm=llm,
        )

        result = await service.answer_question(
            current_user=user(),
            session_id=chat_session().id,
            question="AtlasSearch dung de lam gi?",
        )

        assert resolved_llm.calls == 2
        assert result.grounding_status == GroundingStatus.ANSWERED
        assert "AtlasSearch" in result.assistant_message.content

    run_async(scenario())


def test_false_premise_multi_rule_question_retries_and_corrects() -> None:
    async def scenario() -> None:
        llm = SequentialFakeLLMProvider(
            LLMGenerationResult(
                content="__NO_ANSWER__",
                model="fake",
                finish_reason="stop",
                prompt_tokens=1,
                completion_tokens=1,
                response_time_ms=1,
            ),
            LLMGenerationResult(
                content=(
                    '{"answer":"No. The source states 12 days for the base condition, '
                    "14 days for protected or hazardous categories, and 16 days for the "
                    'special category.","citations":["SOURCE_1"]}'
                ),
                model="fake",
                finish_reason="stop",
                prompt_tokens=1,
                completion_tokens=1,
                response_time_ms=1,
            ),
        )
        service, _, _, _, resolved_llm, _, _ = make_service(
            retrieval=FakeRetrievalService(
                retrieval_result(
                    hit(
                        "Annual leave rules: 12 days for the base condition; 14 days for "
                        "protected or hazardous categories; 16 days for the special category."
                    )
                )
            ),
            llm=llm,
        )

        result = await service.answer_question(
            current_user=user(),
            session_id=chat_session().id,
            question="Does every employee receive 12 annual leave days?",
        )

        assert resolved_llm.calls == 2
        assert result.grounding_status == GroundingStatus.ANSWERED
        assert result.assistant_message.content.startswith("No.")

    run_async(scenario())


def test_yes_no_role_answer_uses_grounded_structured_answer_before_llm() -> None:
    async def scenario() -> None:
        llm = SequentialFakeLLMProvider(
            LLMGenerationResult(
                content=(
                    '{"answer":"CEO Nova Digital la Nguyen Anh Khoa","citations":["SOURCE_1"]}'
                ),
                model="fake",
                finish_reason="stop",
                prompt_tokens=1,
                completion_tokens=1,
                response_time_ms=1,
            ),
            LLMGenerationResult(
                content=(
                    '{"answer":"Khong, CEO Nova Digital la Nguyen Anh Khoa",'
                    '"citations":["SOURCE_1"]}'
                ),
                model="fake",
                finish_reason="stop",
                prompt_tokens=1,
                completion_tokens=1,
                response_time_ms=1,
            ),
        )
        service, _, _, _, _, _, _ = make_service(
            retrieval=FakeRetrievalService(
                retrieval_result(
                    hit("CEO Nova Digital la Nguyen Anh Khoa. CTO Nova Digital la Le Thu Ha.")
                )
            ),
            llm=llm,
        )

        result = await service.answer_question(
            current_user=user(),
            session_id=chat_session().id,
            question="CEO Nova Digital la Le Thu Ha dung khong?",
        )

        assert llm.calls == 0
        assert result.assistant_message.content.startswith("Kh")
        assert "Nguyen Anh Khoa" in result.assistant_message.content

    run_async(scenario())


def test_false_premise_role_question_does_not_require_wrong_person_in_source() -> None:
    async def scenario() -> None:
        llm = SequentialFakeLLMProvider(
            LLMGenerationResult(
                content=(
                    '{"answer":"Khong, CEO Nova Digital la Nguyen Anh Khoa.",'
                    '"polarity":"NO","citations":["SOURCE_1"]}'
                ),
                model="fake",
                finish_reason="stop",
                prompt_tokens=1,
                completion_tokens=1,
                response_time_ms=1,
            ),
        )
        service, _, _, _, _, _, _ = make_service(
            retrieval=FakeRetrievalService(
                retrieval_result(
                    hit(
                        "Ban dieu hanh gia dinh Nguyen Anh Khoa - Tong Giam doc "
                        "(CEO) chiu trach nhiem ket qua kinh doanh cua Nova Digital."
                    )
                )
            ),
            llm=llm,
        )

        result = await service.answer_question(
            current_user=user(),
            session_id=chat_session().id,
            question="CEO Nova Digital co phai la Le Thu Ha khong?",
        )

        assert llm.calls == 0
        assert result.grounding_status == GroundingStatus.ANSWERED
        assert result.assistant_message.content.startswith("Kh")
        assert "Nguyen Anh Khoa" in result.assistant_message.content

    run_async(scenario())


def test_open_person_role_bound_source_uses_structured_answer_before_llm() -> None:
    async def scenario() -> None:
        llm = SequentialFakeLLMProvider(
            LLMGenerationResult(
                content=('{"answer":"Khong Nguyen Anh Khoa la CEO","citations":["SOURCE_1"]}'),
                model="fake",
                finish_reason="stop",
                prompt_tokens=1,
                completion_tokens=1,
                response_time_ms=1,
            ),
            LLMGenerationResult(
                content=('{"answer":"CEO la Nguyen Anh Khoa.","citations":["SOURCE_1"]}'),
                model="fake",
                finish_reason="stop",
                prompt_tokens=1,
                completion_tokens=1,
                response_time_ms=1,
            ),
        )
        service, _, _, _, _, _, _ = make_service(
            retrieval=FakeRetrievalService(
                retrieval_result(hit("Nguyen Anh Khoa - Tong Giam doc (CEO) of Example Digital."))
            ),
            llm=llm,
        )

        result = await service.answer_question(
            current_user=user(),
            session_id=chat_session().id,
            question="CEO Example Digital la ai?",
        )

        assert llm.calls == 0
        assert result.grounding_status == GroundingStatus.ANSWERED
        assert result.assistant_message.content.startswith("CEO")
        assert "Nguyen Anh Khoa" in result.assistant_message.content

    run_async(scenario())


def test_absent_named_entity_role_question_skips_llm() -> None:
    async def scenario() -> None:
        llm = FakeLLMProvider(
            LLMGenerationResult(
                content='{"answer":"CEO la Nguyen Anh Khoa.","citations":["SOURCE_1"]}',
                model="fake",
                finish_reason="stop",
                prompt_tokens=1,
                completion_tokens=1,
                response_time_ms=1,
            )
        )
        service, _, _, retrieval, resolved_llm, _, _ = make_service(
            retrieval=FakeRetrievalService(
                retrieval_result(hit("Nguyen Anh Khoa - Tong Giam doc (CEO) cua Nova Digital."))
            ),
            llm=llm,
        )

        result = await service.answer_question(
            current_user=user(),
            session_id=chat_session().id,
            question="CEO Apple la ai?",
        )

        assert retrieval.calls == 1
        assert resolved_llm.calls == 0
        assert result.grounding_status == GroundingStatus.NO_ANSWER

    run_async(scenario())


def test_role_bound_person_source_uses_structured_answer_before_llm() -> None:
    async def scenario() -> None:
        llm = SequentialFakeLLMProvider(
            LLMGenerationResult(
                content=(
                    '{"answer":"The CTO is Technology Strategy Office.","citations":["SOURCE_1"]}'
                ),
                model="fake",
                finish_reason="stop",
                prompt_tokens=1,
                completion_tokens=1,
                response_time_ms=1,
            ),
            LLMGenerationResult(
                content='{"answer":"The CTO is Le Thu Ha.","citations":["SOURCE_1"]}',
                model="fake",
                finish_reason="stop",
                prompt_tokens=1,
                completion_tokens=1,
                response_time_ms=1,
            ),
        )
        service, _, _, _, resolved_llm, _, _ = make_service(
            retrieval=FakeRetrievalService(
                retrieval_result(
                    hit("The CTO of Nova Digital is Le Thu Ha and manages technology.")
                )
            ),
            llm=llm,
        )

        result = await service.answer_question(
            current_user=user(),
            session_id=chat_session().id,
            question="CTO Nova Digital la ai?",
        )

        assert resolved_llm.calls == 0
        assert "Le Thu Ha" in result.assistant_message.content
        assert result.grounding_status == GroundingStatus.ANSWERED

    run_async(scenario())


def test_numeric_answer_missing_source_unit_retries() -> None:
    async def scenario() -> None:
        llm = SequentialFakeLLMProvider(
            LLMGenerationResult(
                content='{"answer":"The standard work week is 40.","citations":["SOURCE_1"]}',
                model="fake",
                finish_reason="stop",
                prompt_tokens=1,
                completion_tokens=1,
                response_time_ms=1,
            ),
            LLMGenerationResult(
                content='{"answer":"The standard work week is 40 hours.","citations":["SOURCE_1"]}',
                model="fake",
                finish_reason="stop",
                prompt_tokens=1,
                completion_tokens=1,
                response_time_ms=1,
            ),
        )
        service, _, _, _, resolved_llm, _, _ = make_service(
            retrieval=FakeRetrievalService(
                retrieval_result(hit("The standard work week is 40 hours."))
            ),
            llm=llm,
        )

        result = await service.answer_question(
            current_user=user(),
            session_id=chat_session().id,
            question="How many hours is the standard work week?",
        )

        assert resolved_llm.calls == 2
        assert "40 hours" in result.assistant_message.content
        assert result.grounding_status == GroundingStatus.ANSWERED

    run_async(scenario())


def test_negated_qualifier_quantity_answer_is_not_retried() -> None:
    async def scenario() -> None:
        llm = SequentialFakeLLMProvider(
            LLMGenerationResult(
                content=(
                    '{"answer":"Nguoi lao dong lam cong viec nang nhoc, doc hai, nguy '
                    'hiem nhung khong thuoc loai dac biet thi duoc nghi 14 ngay.",'
                    '"citations":["SOURCE_1"]}'
                ),
                model="fake",
                finish_reason="stop",
                prompt_tokens=1,
                completion_tokens=1,
                response_time_ms=1,
            ),
            LLMGenerationResult(
                content="__NO_ANSWER__",
                model="fake",
                finish_reason="stop",
                prompt_tokens=1,
                completion_tokens=1,
                response_time_ms=1,
            ),
        )
        source_text = (
            "12 ngay Cong viec trong dieu kien binh thuong. "
            "Nguoi chua thanh nien hoac cong viec nang nhoc, doc hai, nguy hiem "
            "theo danh muc phap luat: 14 ngay. "
            "16 ngay Cong viec dac biet nang nhoc, doc hai, nguy hiem."
        )
        service, _, _, _, resolved_llm, _, _ = make_service(
            retrieval=FakeRetrievalService(retrieval_result(hit(source_text))),
            llm=llm,
        )

        result = await service.answer_question(
            current_user=user(),
            session_id=chat_session().id,
            question=(
                "Nguoi lao dong lam cong viec nang nhoc, doc hai, nguy hiem nhung "
                "khong thuoc loai dac biet thi duoc nghi hang nam bao nhieu ngay?"
            ),
        )

        assert resolved_llm.calls == 1
        assert result.grounding_status == GroundingStatus.ANSWERED
        assert "14 ngay" in result.assistant_message.content

    run_async(scenario())


def test_weekly_limit_quantity_answer_is_not_retried_for_daily_numbers() -> None:
    async def scenario() -> None:
        llm = SequentialFakeLLMProvider(
            LLMGenerationResult(
                content='{"answer":"48 gio/tuan","citations":["SOURCE_1"]}',
                model="fake",
                finish_reason="stop",
                prompt_tokens=1,
                completion_tokens=1,
                response_time_ms=1,
            ),
            LLMGenerationResult(
                content="__NO_ANSWER__",
                model="fake",
                finish_reason="stop",
                prompt_tokens=1,
                completion_tokens=1,
                response_time_ms=1,
            ),
        )
        source_text = (
            "Gio lam viec binh thuong khong vuot gioi han phap luat: "
            "thong thuong khong qua 08 gio/ngay va 48 gio/tuan; "
            "truong hop bo tri theo tuan co the khong qua 10 gio/ngay "
            "nhung van khong qua 48 gio/tuan."
        )
        service, _, _, _, resolved_llm, _, _ = make_service(
            retrieval=FakeRetrievalService(retrieval_result(hit(source_text))),
            llm=llm,
        )

        result = await service.answer_question(
            current_user=user(),
            session_id=chat_session().id,
            question="Phap luat cho phep toi da bao nhieu gio trong mot tuan?",
        )

        assert resolved_llm.calls == 1
        assert result.grounding_status == GroundingStatus.ANSWERED
        assert "48 gio/tuan" in result.assistant_message.content

    run_async(scenario())


def test_quantity_answer_missing_source_number_retries() -> None:
    async def scenario() -> None:
        llm = SequentialFakeLLMProvider(
            LLMGenerationResult(
                content=('{"answer":"Employees receive 1 day.","citations":["SOURCE_1"]}'),
                model="fake",
                finish_reason="stop",
                prompt_tokens=1,
                completion_tokens=1,
                response_time_ms=1,
            ),
            LLMGenerationResult(
                content=(
                    '{"answer":"Employees receive 12 days of annual leave.",'
                    '"citations":["SOURCE_1"]}'
                ),
                model="fake",
                finish_reason="stop",
                prompt_tokens=1,
                completion_tokens=1,
                response_time_ms=1,
            ),
        )
        service, _, _, _, resolved_llm, _, _ = make_service(
            retrieval=FakeRetrievalService(
                retrieval_result(
                    hit("Employees in normal conditions receive 12 days. Seniority adds 1 day.")
                )
            ),
            llm=llm,
        )

        result = await service.answer_question(
            current_user=user(),
            session_id=chat_session().id,
            question="How many annual leave days do employees receive?",
        )

        assert resolved_llm.calls == 2
        assert "12 days" in result.assistant_message.content
        assert result.grounding_status == GroundingStatus.ANSWERED

    run_async(scenario())


def test_change_answer_uses_complete_deterministic_source_rule() -> None:
    async def scenario() -> None:
        llm = SequentialFakeLLMProvider(
            LLMGenerationResult(
                content=(
                    '{"answer":"Annual leave changes under the stated condition.",'
                    '"citations":["SOURCE_1"]}'
                ),
                model="fake",
                finish_reason="stop",
                prompt_tokens=1,
                completion_tokens=1,
                response_time_ms=1,
            ),
            LLMGenerationResult(
                content=(
                    '{"answer":"After 5 years, annual leave increases by 1 day.",'
                    '"citations":["SOURCE_1"]}'
                ),
                model="fake",
                finish_reason="stop",
                prompt_tokens=1,
                completion_tokens=1,
                response_time_ms=1,
            ),
        )
        service, _, _, _, resolved_llm, _, _ = make_service(
            retrieval=FakeRetrievalService(
                retrieval_result(hit("After 5 years, annual leave increases by 1 day."))
            ),
            llm=llm,
        )

        result = await service.answer_question(
            current_user=user(),
            session_id=chat_session().id,
            question="How does annual leave change after 5 years?",
        )

        assert resolved_llm.calls == 0
        assert "1 day" in result.assistant_message.content
        assert result.grounding_status == GroundingStatus.ANSWERED

    run_async(scenario())


def test_no_hits_skips_llm_and_returns_fixed_no_answer() -> None:
    async def scenario() -> None:
        service, _, _, retrieval, llm, _, _ = make_service(
            retrieval=FakeRetrievalService(retrieval_result())
        )
        result = await service.answer_question(
            current_user=user(), session_id=chat_session().id, question="Question"
        )
        assert retrieval.calls == 1
        assert llm.calls == 0
        assert result.grounding_status == GroundingStatus.NO_ANSWER
        assert result.assistant_message.content.strip()
        assert result.assistant_message.content != "__NO_ANSWER__"

    run_async(scenario())


def test_no_context_budget_skips_llm() -> None:
    async def scenario() -> None:
        service, _, _, _, llm, _, _ = make_service(counter=FakeCounter(huge=True))
        result = await service.answer_question(
            current_user=user(), session_id=chat_session().id, question="Question"
        )
        assert llm.calls == 0
        assert result.grounding_status == GroundingStatus.NO_ANSWER

    run_async(scenario())


def test_context_calls_llm_once_and_answered_status() -> None:
    async def scenario() -> None:
        service, _, _, _, llm, _, _ = make_service()
        result = await service.answer_question(
            current_user=user(), session_id=chat_session().id, question="Question"
        )
        assert llm.calls == 1
        assert result.grounding_status == GroundingStatus.ANSWERED
        assert result.assistant_message.content == "Grounded answer [1]"

    run_async(scenario())


def test_compound_answer_repairs_only_failed_claim_and_preserves_valid_claim() -> None:
    async def scenario() -> None:
        second_hit = replace(
            hit("Security timeout is 15 minutes."),
            chunk_id=UUID("00000000-0000-0000-0000-000000000102"),
            document_id=UUID("00000000-0000-0000-0000-000000000202"),
            document_title="Security policy",
        )
        llm = SequentialFakeLLMProvider(
            LLMGenerationResult(
                content=(
                    '{"claims":['
                    '{"claim_id":"CLAIM_1","answer":"Remote limit is 2 days.",'
                    '"citations":["SOURCE_1","SOURCE_2"]},'
                    '{"claim_id":"CLAIM_2","answer":"Security timeout is 5 minutes.",'
                    '"citations":["SOURCE_1","SOURCE_2"]}'
                    "]}"
                ),
                model="fake",
                finish_reason="stop",
                prompt_tokens=10,
                completion_tokens=10,
                response_time_ms=10,
            ),
            LLMGenerationResult(
                content=(
                    '{"claims":[{"claim_id":"CLAIM_2",'
                    '"answer":"Security timeout is 15 minutes.",'
                    '"citations":["SOURCE_1"]}]}'
                ),
                model="fake",
                finish_reason="stop",
                prompt_tokens=5,
                completion_tokens=5,
                response_time_ms=5,
            ),
        )
        citation_validation = FakeCitationValidationService()
        service, _, _, resolved_retrieval, resolved_llm, _, _ = make_service(
            retrieval=FakeRetrievalService(
                (
                    retrieval_result(hit("Remote limit is 2 days.")),
                    retrieval_result(second_hit),
                )
            ),
            llm=llm,
            citation_validation=citation_validation,
        )

        result = await service.answer_question(
            current_user=user(),
            session_id=chat_session().id,
            question="What is the remote limit and how many minutes is security timeout?",
        )

        assert resolved_llm.calls == 2
        assert resolved_retrieval.queries[0] == (
            "What is the remote limit and how many minutes is security timeout?"
        )
        assert len(resolved_retrieval.queries) == 3
        assert result.grounding_status == GroundingStatus.ANSWERED
        assert "Remote limit is 2 days" in result.assistant_message.content
        assert "Security timeout is 15 minutes" in result.assistant_message.content
        assert "[SOURCE_1]" in citation_validation.answers[-1]
        assert "[SOURCE_2]" in citation_validation.answers[-1]
        repair_prompt = resolved_llm.message_history[1][1].content
        assert "CLAIM_2" in repair_prompt
        assert "CLAIM_1:" not in repair_prompt

    run_async(scenario())


def test_compound_overtime_claim_repairs_omitted_bound_day_type_rate() -> None:
    async def scenario() -> None:
        generic_ot_policy = " ".join(
            (
                "Thời gian tự nguyện làm thêm không có phê duyệt",
                "có thể không được ghi nhận là OT.",
            )
        )

        def prompt_source(index: int, text: str) -> PromptSource:
            return PromptSource(
                marker=f"[SOURCE_{index}]",
                source_type=CitationSourceType.INTERNAL,
                document_title="Work policy",
                text=text,
                page_numbers=(index,),
                start_page=index,
                end_page=index,
                hybrid_score=1.0,
                chunk_id=UUID(f"00000000-0000-0000-0006-{index:012d}"),
                document_id=UUID(f"00000000-0000-0000-0007-{index:012d}"),
            )

        registry = PromptSourceRegistry(
            sources=(
                prompt_source(
                    1,
                    "On-call không tự động được coi là thời gian làm thêm; "
                    "thời gian thực tế xử lý sự cố phải được ghi nhận.",
                ),
                prompt_source(
                    2,
                    generic_ot_policy,
                ),
                prompt_source(
                    3,
                    "Làm thêm ngày nghỉ hằng tuần: ít nhất 200%.\nLàm thêm ngày lễ: ít nhất 300%.",
                ),
            )
        )
        needs = (
            "Thời gian on-call xử lý sự cố được ghi nhận thế nào",
            "Tiền OT được xử lý thế nào vào Chủ nhật",
        )
        initial = LLMGenerationResult(
            content=(
                '{"claims":['
                '{"claim_id":"CLAIM_1",'
                '"answer":"On-call không tự động được coi là thời gian làm thêm; '
                'thời gian thực tế xử lý sự cố phải được ghi nhận.",'
                '"citations":["SOURCE_1"]},'
                '{"claim_id":"CLAIM_2",'
                '"answer":"Thời gian tự nguyện làm thêm không có phê duyệt có thể '
                'không được ghi nhận là OT.","citations":["SOURCE_2"]}'
                "]}"
            ),
            model="fake",
            finish_reason="stop",
            prompt_tokens=1,
            completion_tokens=1,
            response_time_ms=1,
        )
        llm = SequentialFakeLLMProvider(
            LLMGenerationResult(
                content="__NO_ANSWER__",
                model="fake",
                finish_reason="stop",
                prompt_tokens=1,
                completion_tokens=1,
                response_time_ms=1,
            )
        )
        service, _, _, _, _, _, _ = make_service(llm=llm)
        generic_validation = await service.claim_validation_service.validate(
            question=needs[1],
            answer=generic_ot_policy,
            source_registry=registry,
            cited_source_labels=("SOURCE_2",),
            require_subject_attribute_alignment=True,
        )
        assert generic_validation.status.value == "SUPPORTED"
        validated = await service._validated_structured_claims(
            initial.content,
            expected_claim_ids=("CLAIM_1", "CLAIM_2"),
            information_needs=needs,
            source_registry=registry,
        )
        assert tuple(validated) == ("CLAIM_1",)

        draft = await service._compound_draft_with_claim_repair(
            initial,
            information_needs=needs,
            source_registry=registry,
            current_user=user(),
            provider=llm,
            grounding_question="Thời gian on-call và tiền OT Chủ nhật được xử lý thế nào?",
        )
        assert llm.calls == 1
        assert draft.grounding_status == GroundingStatus.ANSWERED
        assert "thời gian thực tế xử lý sự cố" in draft.content
        assert "Ít nhất 200%" in draft.content
        assert "[2]" in draft.content

    run_async(scenario())


def test_compound_overtime_rate_completeness_does_not_invent_conflict_precedence() -> None:
    def registry(*texts: str) -> PromptSourceRegistry:
        return PromptSourceRegistry(
            sources=tuple(
                PromptSource(
                    marker=f"[SOURCE_{index}]",
                    source_type=CitationSourceType.INTERNAL,
                    document_title="Work policy",
                    text=text,
                    page_numbers=(index,),
                    start_page=index,
                    end_page=index,
                    hybrid_score=1.0,
                    chunk_id=UUID(f"00000000-0000-0000-0006-{index:012d}"),
                    document_id=UUID(f"00000000-0000-0000-0007-{index:012d}"),
                )
                for index, text in enumerate(texts, start=1)
            )
        )

    question = "How is overtime on Sunday calculated?"
    answer = "Overtime is recorded separately."
    assert not _structured_claim_missing_bound_overtime_rate(
        question=question,
        answer=answer,
        source_registry=registry("Holiday overtime: at least 300%."),
    )
    assert not _structured_claim_missing_bound_overtime_rate(
        question=question,
        answer=answer,
        source_registry=registry(
            "Weekly rest overtime: at least 200%.",
            "Weekly rest overtime: at least 250%.",
        ),
    )


def test_compound_on_call_claim_repairs_missing_standby_work_distinction() -> None:
    async def scenario() -> None:
        def prompt_source(index: int, text: str) -> PromptSource:
            return PromptSource(
                marker=f"[SOURCE_{index}]",
                source_type=CitationSourceType.INTERNAL,
                document_title="Work policy",
                text=text,
                page_numbers=(index,),
                start_page=index,
                end_page=index,
                hybrid_score=1.0,
                chunk_id=UUID(f"00000000-0000-0000-0008-{index:012d}"),
                document_id=UUID(f"00000000-0000-0000-0009-{index:012d}"),
            )

        registry = PromptSourceRegistry(
            sources=(
                prompt_source(
                    1,
                    "On-call không tự động được coi là thời gian làm thêm; "
                    "thời gian thực tế xử lý sự cố phải được ghi nhận theo chính sách.",
                ),
                prompt_source(2, "Làm thêm ngày nghỉ hằng tuần: ít nhất 200%."),
            )
        )
        needs = (
            "Thời gian on-call xử lý sự cố được ghi nhận thế nào",
            "Tiền OT được xử lý thế nào vào Chủ nhật",
        )
        generic_time_answer = "Thời gian thực tế xử lý sự cố phải được ghi nhận theo chính sách."
        initial = LLMGenerationResult(
            content=(
                '{"claims":['
                '{"claim_id":"CLAIM_1",'
                '"answer":"Thời gian thực tế xử lý sự cố phải được ghi nhận theo chính sách.",'
                '"citations":["SOURCE_1"]},'
                '{"claim_id":"CLAIM_2","answer":"Ít nhất 200%.",'
                '"citations":["SOURCE_2"]}'
                "]}"
            ),
            model="fake",
            finish_reason="stop",
            prompt_tokens=1,
            completion_tokens=1,
            response_time_ms=1,
        )
        llm = SequentialFakeLLMProvider(
            LLMGenerationResult(
                content="__NO_ANSWER__",
                model="fake",
                finish_reason="stop",
                prompt_tokens=1,
                completion_tokens=1,
                response_time_ms=1,
            )
        )
        service, _, _, _, _, _, _ = make_service(llm=llm)
        generic_validation = await service.claim_validation_service.validate(
            question=needs[0],
            answer=generic_time_answer,
            source_registry=registry,
            cited_source_labels=("SOURCE_1",),
            require_subject_attribute_alignment=True,
        )
        assert generic_validation.status.value == "SUPPORTED"
        validated = await service._validated_structured_claims(
            initial.content,
            expected_claim_ids=("CLAIM_1", "CLAIM_2"),
            information_needs=needs,
            source_registry=registry,
        )
        assert tuple(validated) == ("CLAIM_2",)

        draft = await service._compound_draft_with_claim_repair(
            initial,
            information_needs=needs,
            source_registry=registry,
            current_user=user(),
            provider=llm,
            grounding_question="Thời gian on-call khi xử lý sự cố và tiền OT được tính thế nào?",
        )
        assert llm.calls == 1
        assert draft.grounding_status == GroundingStatus.ANSWERED
        assert "On-call không tự động" in draft.content
        assert "thời gian thực tế xử lý sự cố" in draft.content
        assert "Ít nhất 200%" in draft.content

    run_async(scenario())


def test_policy_clause_repair_keeps_wrapped_connector_continuation() -> None:
    clause = _shortest_source_clause_for_groups(
        "On-call không tự động được coi là thời gian làm thêm; "
        "thời gian thực tế xử lý sự cố phải được ghi nhận theo\n"
        "quy định của công ty và pháp luật.",
        required_groups=(("on-call",), ("khong tu dong",), ("thoi gian thuc te xu ly",)),
    )
    assert clause is not None
    assert "theo quy định của công ty và pháp luật" in clause


def test_on_call_time_completeness_requires_explicit_source_relation() -> None:
    source = PromptSource(
        marker="[SOURCE_1]",
        source_type=CitationSourceType.INTERNAL,
        document_title="Work policy",
        text="On-call incident handling time is recorded separately for overtime assessment.",
        page_numbers=(1,),
        start_page=1,
        end_page=1,
        hybrid_score=1.0,
        chunk_id=UUID("00000000-0000-0000-0008-000000000001"),
        document_id=UUID("00000000-0000-0000-0009-000000000001"),
    )
    registry = PromptSourceRegistry(sources=(source,))
    assert not _structured_claim_missing_on_call_time_relation(
        question="How is on-call incident time recorded?",
        answer="Incident handling time is recorded separately.",
        source_registry=registry,
    )
    assert not _structured_claim_missing_on_call_time_relation(
        question="How much overtime is paid on a weekly rest day?",
        answer="At least 200%.",
        source_registry=registry,
    )


def test_compound_answer_never_exposes_valid_claim_when_required_repair_fails() -> None:
    async def scenario() -> None:
        second_hit = replace(
            hit("Security timeout is 15 minutes."),
            chunk_id=UUID("00000000-0000-0000-0000-000000000102"),
            document_id=UUID("00000000-0000-0000-0000-000000000202"),
        )
        llm = SequentialFakeLLMProvider(
            LLMGenerationResult(
                content=(
                    '{"claims":[{"claim_id":"CLAIM_1",'
                    '"answer":"Remote limit is 2 days.",'
                    '"citations":["SOURCE_1"]}]}'
                ),
                model="fake",
                finish_reason="stop",
                prompt_tokens=10,
                completion_tokens=10,
                response_time_ms=10,
            ),
            LLMGenerationResult(
                content="__NO_ANSWER__",
                model="fake",
                finish_reason="stop",
                prompt_tokens=5,
                completion_tokens=1,
                response_time_ms=5,
            ),
        )
        service, _, _, _, resolved_llm, _, _ = make_service(
            retrieval=FakeRetrievalService(
                (
                    retrieval_result(hit("Remote limit is 2 days.")),
                    retrieval_result(second_hit),
                )
            ),
            llm=llm,
        )

        result = await service.answer_question(
            current_user=user(),
            session_id=chat_session().id,
            question="What is the remote limit and how many minutes is security timeout?",
        )

        assert resolved_llm.calls == 2
        assert result.grounding_status == GroundingStatus.NO_ANSWER
        assert "Remote limit is 2 days" not in result.assistant_message.content

    run_async(scenario())


def test_compound_deterministic_repair_recovers_security_and_allowance_claims() -> None:
    async def scenario() -> None:
        initial = LLMGenerationResult(
            content=(
                '{"claims":['
                '{"claim_id":"CLAIM_1","answer":"Hybrid duoc 2 ngay/tuan.",'
                '"citations":["SOURCE_3"]},'
                '{"claim_id":"CLAIM_2","answer":"Hybrid duoc 500.000 d/thang.",'
                '"citations":["SOURCE_3"]}'
                "]}"
            ),
            model="fake",
            finish_reason="stop",
            prompt_tokens=1,
            completion_tokens=1,
            response_time_ms=1,
        )
        llm = SequentialFakeLLMProvider(
            LLMGenerationResult(
                content=(
                    '[{"claim_id":"CLAIM_1","answer":"Nhan vien hybrid cham cong tren HRM '
                    'bang tai khoan ca nhan va MFA.","citations":["SOURCE_3"]},'
                    '{"claim_id":"CLAIM_2","answer":"Duoc 500.000 d/thang.",'
                    '"citations":["SOURCE_3"]}]'
                ),
                model="fake",
                finish_reason="stop",
                prompt_tokens=1,
                completion_tokens=1,
                response_time_ms=1,
            )
        )
        service, _, _, _, _, _, _ = make_service(llm=llm)

        def prompt_source(index: int, title: str, text: str) -> PromptSource:
            return PromptSource(
                marker=f"[SOURCE_{index}]",
                source_type=CitationSourceType.INTERNAL,
                document_title=title,
                text=text,
                page_numbers=(index,),
                start_page=index,
                end_page=index,
                hybrid_score=1.0,
                chunk_id=UUID(f"00000000-0000-0000-0006-{index:012d}"),
                document_id=UUID(f"00000000-0000-0000-0007-{index:012d}"),
            )

        registry = PromptSourceRegistry(
            sources=(
                prompt_source(
                    1,
                    "Chinh sach lam viec va cham cong",
                    "Su dung thiet bi duoc phe duyet, VPN/MFA khi ap dung; "
                    "khong lam viec voi du lieu mat tren thiet bi hoac mang khong an toan.",
                ),
                prompt_source(
                    2,
                    "Chinh sach tien luong phu cap va thuong",
                    "Hybrid / Remote stipend 500.000 d/thang cho nhan vien duoc phe duyet "
                    "che do hybrid/remote thuong xuyen.",
                ),
                prompt_source(
                    3,
                    "Chinh sach cham cong",
                    "Nhan vien hybrid cham cong tren HRM bang tai khoan ca nhan va MFA.",
                ),
            )
        )
        draft = await service._compound_draft_with_claim_repair(
            initial,
            information_needs=(
                "Nhan vien hybrid can tuan thu bao mat nao khi lam o nha",
                "Nhan vien hybrid duoc phu cap bao nhieu moi thang",
            ),
            source_registry=registry,
            current_user=user(),
            provider=llm,
            grounding_question=(
                "Nhan vien hybrid can tuan thu bao mat nao khi lam o nha va "
                "duoc phu cap bao nhieu moi thang?"
            ),
        )

        assert draft.grounding_status == GroundingStatus.ANSWERED
        assert "VPN/MFA" in draft.content
        assert "500.000" in draft.content

    run_async(scenario())


def test_llm_sentinel_returns_no_answer_status() -> None:
    async def scenario() -> None:
        llm = FakeLLMProvider(
            LLMGenerationResult(
                content="__NO_ANSWER__",
                model="fake",
                finish_reason="stop",
                prompt_tokens=1,
                completion_tokens=1,
                response_time_ms=1,
            )
        )
        service, _, _, _, _, _, _ = make_service(llm=llm)
        result = await service.answer_question(
            current_user=user(), session_id=chat_session().id, question="Question"
        )
        assert result.grounding_status == GroundingStatus.NO_ANSWER
        assert result.assistant_message.content != "__NO_ANSWER__"

    run_async(scenario())


def test_service_does_not_return_context_chunks_or_embeddings() -> None:
    async def scenario() -> None:
        service, _, _, _, _, _, _ = make_service()
        result = await service.answer_question(
            current_user=user(), session_id=chat_session().id, question="Question"
        )
        assert not hasattr(result, "context")
        assert not hasattr(result, "embedding")

    run_async(scenario())


def test_llm_failure_persists_no_messages() -> None:
    async def scenario() -> None:
        service, _, _, _, _, message_service, _ = make_service(
            llm=FakeLLMProvider(LLMError(LLMFailureCode.LLM_TIMEOUT))
        )
        with pytest.raises(LLMTimeoutApplicationError):
            await service.answer_question(
                current_user=user(), session_id=chat_session().id, question="Question"
            )
        assert message_service.calls == []

    run_async(scenario())


def test_retrieval_failure_persists_no_messages() -> None:
    async def scenario() -> None:
        service, _, _, _, _, message_service, _ = make_service(
            retrieval=FakeRetrievalService(
                RetrievalError(RetrievalFailureCode.HYBRID_RETRIEVAL_FAILED)
            )
        )
        with pytest.raises(ChatRetrievalFailedError):
            await service.answer_question(
                current_user=user(), session_id=chat_session().id, question="Question"
            )
        assert message_service.calls == []

    run_async(scenario())


def test_success_persists_user_and_assistant_atomically_with_metrics() -> None:
    async def scenario() -> None:
        service, session_repo, _, _, _, message_service, _ = make_service()
        result = await service.answer_question(
            current_user=user(), session_id=chat_session().id, question="  Question  "
        )
        assert [call["role"] for call in message_service.calls] == [
            ChatMessageRole.USER,
            ChatMessageRole.ASSISTANT,
        ]
        user_call, assistant_call = message_service.calls
        assert user_call["content"] == "Question"
        assert user_call["retrieval_query"] is None
        assert user_call["prompt_tokens"] is None
        assert assistant_call["retrieval_query"] == "Question"
        assert assistant_call["response_time_ms"] == 123
        assert assistant_call["prompt_tokens"] == 11
        assert assistant_call["completion_tokens"] == 5
        assert user_call["created_at"] < assistant_call["created_at"]
        assert session_repo.touched_at == assistant_call["created_at"]
        assert result.retrieved_chunk_count == 1

    run_async(scenario())


def audit_logs_from(service: GroundedAnswerService) -> list[AuditLog]:
    return [
        item for item in service.session_provider.sessions[-1].added if isinstance(item, AuditLog)
    ]


def test_answered_chat_creates_safe_audit() -> None:
    async def scenario() -> None:
        service, _, _, _, _, _, _ = make_service()
        await service.answer_question(
            current_user=user(),
            session_id=chat_session().id,
            question="CONFIDENTIAL_AUDIT_QUESTION",
        )

        audit_logs = audit_logs_from(service)
        assert [audit_log.action for audit_log in audit_logs] == [
            "CHAT_QUESTION_SUBMITTED",
            "CHAT_ANSWER_GENERATED",
        ]
        assert all(audit_log.outcome == "SUCCESS" for audit_log in audit_logs)
        assert all(audit_log.user_id == user().id for audit_log in audit_logs)
        assert audit_logs[0].metadata_json == {"grounding_status": "ANSWERED"}
        assert audit_logs[1].metadata_json == {
            "grounding_status": "ANSWERED",
            "citation_count": 1,
        }

    run_async(scenario())


def test_no_answer_chat_creates_safe_audit() -> None:
    async def scenario() -> None:
        service, _, _, _, _, _, _ = make_service(retrieval=FakeRetrievalService(retrieval_result()))
        await service.answer_question(
            current_user=user(), session_id=chat_session().id, question="Question"
        )

        audit_logs = audit_logs_from(service)
        assert [audit_log.action for audit_log in audit_logs] == [
            "CHAT_QUESTION_SUBMITTED",
            "CHAT_NO_ANSWER_GENERATED",
        ]
        assert audit_logs[0].metadata_json == {"grounding_status": "NO_ANSWER"}
        assert audit_logs[1].metadata_json == {
            "grounding_status": "NO_ANSWER",
            "citation_count": 0,
        }

    run_async(scenario())


@pytest.mark.parametrize(
    "marker",
    [
        "CONFIDENTIAL_AUDIT_QUESTION",
        "CONFIDENTIAL_AUDIT_ANSWER",
        "CONFIDENTIAL_AUDIT_PROMPT",
        "CONFIDENTIAL_AUDIT_CONTEXT",
        "CONFIDENTIAL_AUDIT_EXCERPT",
    ],
)
def test_chat_audit_has_no_sensitive_content(marker: str) -> None:
    async def scenario() -> None:
        llm = FakeLLMProvider(
            LLMGenerationResult(
                content=f'{{"answer":"{marker}","citations":["SOURCE_1"]}}',
                model="fake",
                finish_reason="stop",
                prompt_tokens=11,
                completion_tokens=5,
                response_time_ms=123,
            )
        )
        service, _, _, _, _, _, _ = make_service(llm=llm)
        await service.answer_question(
            current_user=user(), session_id=chat_session().id, question=marker
        )

        serialized = str(
            [
                {
                    "action": audit_log.action,
                    "entity_type": audit_log.entity_type,
                    "entity_id": str(audit_log.entity_id),
                    "metadata": audit_log.metadata_json,
                }
                for audit_log in audit_logs_from(service)
            ]
        )
        assert marker not in serialized

    run_async(scenario())


def test_chat_audit_records_grounding_status() -> None:
    async def scenario() -> None:
        service, _, _, _, _, _, _ = make_service()
        await service.answer_question(
            current_user=user(), session_id=chat_session().id, question="Question"
        )

        assert {row.metadata_json["grounding_status"] for row in audit_logs_from(service)} == {
            "ANSWERED"
        }

    run_async(scenario())


def test_chat_audit_records_citation_count_only() -> None:
    async def scenario() -> None:
        citation_marker = "CONFIDENTIAL_AUDIT_EXCERPT"
        service, _, _, _, _, _, _ = make_service(
            citation_validation=FakeCitationValidationService(
                citations=(SimpleNamespace(excerpt=citation_marker),)
            )
        )
        await service.answer_question(
            current_user=user(), session_id=chat_session().id, question="Question"
        )

        answer_audit = audit_logs_from(service)[1]
        assert answer_audit.metadata_json == {
            "grounding_status": "ANSWERED",
            "citation_count": 1,
        }
        assert citation_marker not in str(answer_audit.metadata_json)

    run_async(scenario())


def test_grounded_answer_is_provider_independent() -> None:
    async def scenario() -> None:
        llm = FakeLLMProvider(
            LLMGenerationResult(
                content='{"answer":"Provider-independent answer","citations":["SOURCE_1"]}',
                model="fake",
                finish_reason="stop",
                prompt_tokens=1,
                completion_tokens=1,
                response_time_ms=1,
                provider="gemini",
            )
        )
        service, _, _, _, _, _, _ = make_service(llm=llm)

        result = await service.answer_question(
            current_user=user(), session_id=chat_session().id, question="Question"
        )

        assert result.grounding_status == GroundingStatus.ANSWERED
        assert result.assistant_message.content == "Provider-independent answer [1]"

    run_async(scenario())


def test_answered_result_without_citations_returns_no_answer_safely() -> None:
    async def scenario() -> None:
        service, _, _, _, _, message_service, _ = make_service(
            citation_validation=FakeCitationValidationService(citations=())
        )

        result = await service.answer_question(
            current_user=user(), session_id=chat_session().id, question="Question"
        )

        assert result.grounding_status == GroundingStatus.NO_ANSWER
        assert result.assistant_message.content.strip()
        assert "Grounded answer" not in result.assistant_message.content
        assert [call["role"] for call in message_service.calls] == [
            ChatMessageRole.USER,
            ChatMessageRole.ASSISTANT,
        ]

    run_async(scenario())


@pytest.mark.parametrize(
    "content",
    [
        '{"answer":"Grounded answer"}',
        '{"answer":"","citations":["SOURCE_1"]}',
        '{"answer":"[SOURCE_1]","citations":["SOURCE_1"]}',
        '{"answer":"Grounded answer","citations":[]}',
        '{"answer":"<complete answer>","citations":["SOURCE_1"]}',
    ],
)
def test_invalid_structured_llm_output_returns_no_answer_safely(content: str) -> None:
    async def scenario() -> None:
        service, _, _, _, _, message_service, _ = make_service(
            llm=FakeLLMProvider(
                LLMGenerationResult(
                    content=content,
                    model="fake",
                    finish_reason="stop",
                    prompt_tokens=1,
                    completion_tokens=1,
                    response_time_ms=1,
                )
            )
        )

        result = await service.answer_question(
            current_user=user(), session_id=chat_session().id, question="Question"
        )

        assert result.grounding_status == GroundingStatus.NO_ANSWER
        assert result.assistant_message.content.strip()
        assert content not in result.assistant_message.content
        assert [call["role"] for call in message_service.calls] == [
            ChatMessageRole.USER,
            ChatMessageRole.ASSISTANT,
        ]

    run_async(scenario())


def test_provider_cannot_inject_unselected_citation() -> None:
    async def scenario() -> None:
        from app.citations.errors import CitationFailureCode, CitationValidationError

        class RejectingCitationValidationService:
            async def validate_and_map(self, *, answer: str, source_registry, current_user):  # noqa: ANN001
                raise CitationValidationError(CitationFailureCode.CITATION_MARKER_UNKNOWN)

        service, _, _, _, _, message_service, _ = make_service(
            llm=FakeLLMProvider(
                LLMGenerationResult(
                    content='{"answer":"Invented citation","citations":["SOURCE_999"]}',
                    model="fake",
                    finish_reason="stop",
                    prompt_tokens=1,
                    completion_tokens=1,
                    response_time_ms=1,
                )
            ),
            citation_validation=RejectingCitationValidationService(),
        )

        result = await service.answer_question(
            current_user=user(), session_id=chat_session().id, question="Question"
        )

        assert result.grounding_status == GroundingStatus.NO_ANSWER
        assert "Invented citation" not in result.assistant_message.content
        assert [call["role"] for call in message_service.calls] == [
            ChatMessageRole.USER,
            ChatMessageRole.ASSISTANT,
        ]

    run_async(scenario())


def test_invalid_citation_fallback_logs_content_free_warning(
    caplog: pytest.LogCaptureFixture,
) -> None:
    question = "Question about QUESTION_TEXT_MARKER policy?"
    invented_answer = "ANSWER_TEXT_MARKER invented entitlement"

    async def scenario() -> FakeLLMProvider:
        from app.citations.errors import CitationFailureCode, CitationValidationError

        class RejectingCitationValidationService:
            async def validate_and_map(self, *, answer: str, source_registry, current_user):  # noqa: ANN001
                raise CitationValidationError(CitationFailureCode.CITATION_MARKER_UNKNOWN)

        llm = FakeLLMProvider(
            LLMGenerationResult(
                content=f'{{"answer":"{invented_answer}","citations":["SOURCE_999"]}}',
                model="fake",
                finish_reason="stop",
                prompt_tokens=1,
                completion_tokens=1,
                response_time_ms=1,
            )
        )
        service, *_ = make_service(
            llm=llm, citation_validation=RejectingCitationValidationService()
        )

        result = await service.answer_question(
            current_user=user(), session_id=chat_session().id, question=question
        )

        assert result.grounding_status == GroundingStatus.NO_ANSWER
        assert result.assistant_citations == ()
        return llm

    with caplog.at_level(logging.WARNING, logger="app.services.grounded_answer_service"):
        llm = asyncio.run(scenario())

    assert llm.calls >= 1
    records = [
        record
        for record in caplog.records
        if getattr(record, "error_code", None) == "CITATION_VALIDATION_FAILED"
    ]
    assert len(records) == 1
    record = records[0]
    assert record.levelno == logging.WARNING
    assert record.conversation_id == str(chat_session().id)
    assert record.reason == "CITATION_MARKER_UNKNOWN"
    assert record.marker_count == 1
    logged = record.getMessage() + repr(vars(record))
    for sensitive in ("QUESTION_TEXT_MARKER", "ANSWER_TEXT_MARKER", "allowed context"):
        assert sensitive not in logged


def test_no_answer_policy_remains_provider_independent() -> None:
    async def scenario() -> None:
        llm = FakeLLMProvider(
            LLMGenerationResult(
                content="__NO_ANSWER__",
                model="fake",
                finish_reason="stop",
                prompt_tokens=1,
                completion_tokens=1,
                response_time_ms=1,
                provider="anthropic",
            )
        )
        service, _, _, _, _, _, _ = make_service(llm=llm)

        result = await service.answer_question(
            current_user=user(), session_id=chat_session().id, question="Question"
        )

        assert result.grounding_status == GroundingStatus.NO_ANSWER
        assert result.assistant_message.content != "__NO_ANSWER__"

    run_async(scenario())


def test_provider_error_does_not_create_assistant_message() -> None:
    async def scenario() -> None:
        service, _, _, _, _, message_service, _ = make_service(
            llm=FakeLLMProvider(LLMError(LLMFailureCode.LLM_PROVIDER_TIMEOUT))
        )

        with pytest.raises(LLMProviderTimeoutStandardApplicationError):
            await service.answer_question(
                current_user=user(), session_id=chat_session().id, question="Question"
            )
        assert message_service.calls == []

    run_async(scenario())


def test_internal_only_does_not_call_web_search() -> None:
    async def scenario() -> None:
        web_search = FakeWebSearchService(web_results())
        service, _, _, _, _, _, _ = make_service(
            settings_obj=settings(
                web_search_enabled=True,
                web_search_mode="internal_only",
                web_search_provider="mock",
            ),
            web_search_service=web_search,
        )

        await service.answer_question(
            current_user=user(), session_id=chat_session().id, question="latest policy"
        )

        assert web_search.queries == []

    run_async(scenario())


def test_hybrid_current_question_merges_internal_and_web_context() -> None:
    async def scenario() -> None:
        web_search = FakeWebSearchService(web_results("web docs context"))
        service, _, _, retrieval, llm, _, _ = make_service(
            settings_obj=settings(
                web_search_enabled=True,
                web_search_mode="hybrid",
                web_search_provider="mock",
            ),
            web_search_service=web_search,
        )

        await service.answer_question(
            current_user=user(),
            session_id=chat_session().id,
            question="latest Azure AI update",
        )

        assert retrieval.calls == 1
        assert web_search.queries == ["latest Azure AI update"]
        user_prompt = llm.messages[1].content
        assert "Document title: Document" in user_prompt
        assert "Source type: WEB" in user_prompt
        assert "web docs context" in user_prompt
        assert "https://learn.microsoft.com" not in user_prompt

    run_async(scenario())


def test_web_only_skips_internal_retrieval_and_uses_web_context() -> None:
    async def scenario() -> None:
        web_search = FakeWebSearchService(web_results("web-only context"))
        retrieval = FakeRetrievalService(
            RetrievalError(RetrievalFailureCode.HYBRID_RETRIEVAL_FAILED)
        )
        llm = FakeLLMProvider(
            LLMGenerationResult(
                content='{"answer":"Web answer","citations":["SOURCE_1"]}',
                model="fake",
                finish_reason="stop",
                prompt_tokens=1,
                completion_tokens=1,
                response_time_ms=1,
            )
        )
        service, _, _, _, resolved_llm, _, _ = make_service(
            settings_obj=settings(
                web_search_enabled=True,
                web_search_mode="web_only",
                web_search_provider="mock",
            ),
            retrieval=retrieval,
            llm=llm,
            web_search_service=web_search,
        )

        result = await service.answer_question(
            current_user=user(), session_id=chat_session().id, question="Search web"
        )

        assert retrieval.calls == 0
        assert web_search.queries == ["Search web"]
        assert "Source type: WEB" in resolved_llm.messages[1].content
        assert "Document title: Document" not in resolved_llm.messages[1].content
        assert result.grounding_status == GroundingStatus.ANSWERED

    run_async(scenario())


def test_hybrid_web_search_failure_falls_back_to_internal_context() -> None:
    async def scenario() -> None:
        web_search = FakeWebSearchService(
            WebSearchError(WebSearchFailureCode.WEB_SEARCH_PROVIDER_TIMEOUT)
        )
        service, _, _, _, llm, _, _ = make_service(
            settings_obj=settings(
                web_search_enabled=True,
                web_search_mode="hybrid",
                web_search_provider="mock",
            ),
            web_search_service=web_search,
        )

        result = await service.answer_question(
            current_user=user(),
            session_id=chat_session().id,
            question="latest policy update",
        )

        assert web_search.queries == ["latest policy update"]
        assert "Document title: Document" in llm.messages[1].content
        assert "Source type: WEB" not in llm.messages[1].content
        assert result.grounding_status == GroundingStatus.ANSWERED

    run_async(scenario())


def test_web_only_provider_failure_returns_no_answer_without_llm() -> None:
    async def scenario() -> None:
        web_search = FakeWebSearchService(
            WebSearchError(WebSearchFailureCode.WEB_SEARCH_PROVIDER_UNAVAILABLE)
        )
        service, _, _, retrieval, llm, _, _ = make_service(
            settings_obj=settings(
                web_search_enabled=True,
                web_search_mode="web_only",
                web_search_provider="mock",
            ),
            web_search_service=web_search,
        )

        result = await service.answer_question(
            current_user=user(), session_id=chat_session().id, question="Search web"
        )

        assert retrieval.calls == 0
        assert llm.calls == 0
        assert result.grounding_status == GroundingStatus.NO_ANSWER

    run_async(scenario())


def test_web_search_query_uses_current_question_not_conversation_memory() -> None:
    async def scenario() -> None:
        message_repo = FakeMessageRepository(
            history=(
                memory_row(1, ChatMessageRole.USER, "CONFIDENTIAL_HISTORY"),
                memory_row(2, ChatMessageRole.ASSISTANT, "CONFIDENTIAL_ANSWER"),
            )
        )
        web_search = FakeWebSearchService(web_results("web context"))
        service, _, _, retrieval, _, _, _ = make_service(
            message_repository=message_repo,
            retrieval=FakeRetrievalService(retrieval_result()),
            settings_obj=settings(
                web_search_enabled=True,
                web_search_mode="hybrid",
                web_search_provider="mock",
            ),
            web_search_service=web_search,
        )

        await service.answer_question(
            current_user=user(),
            session_id=chat_session().id,
            question="Current web question",
        )

        assert retrieval.queries[0] == "Current web question"
        assert web_search.queries == ["Current web question"]

    run_async(scenario())


def test_answer_question_cancellation_reaches_provider_and_persists_nothing() -> None:
    async def scenario() -> None:
        slow_provider = SlowCancellableLLMProvider()
        service, _, _, _, _, message_service, citation_repository = make_service(llm=slow_provider)
        task = asyncio.create_task(
            service.answer_question(
                current_user=user(),
                session_id=chat_session().id,
                question="Question",
            )
        )
        await asyncio.wait_for(slow_provider.started.wait(), timeout=1.0)

        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task

        assert slow_provider.cancelled is True
        assert message_service.calls == []
        assert citation_repository.calls == []

    run_async(scenario())


def test_preserve_reranked_hit_order_keeps_reranker_authoritative() -> None:
    reranker_first = replace(
        hit("Engineering Manager 42 - 70 trieu dong"),
        chunk_id=UUID("00000000-0000-0000-0000-000000000121"),
        chunk_index=10,
        reranker_score=120.0,
    )

    prompt_first = replace(
        hit("Generic salary and manager policy context"),
        chunk_id=UUID("00000000-0000-0000-0000-000000000122"),
        chunk_index=11,
        reranker_score=None,
    )

    ranked = _preserve_reranked_hit_order(
        (reranker_first,),
        (prompt_first, reranker_first),
    )

    assert [item.chunk_id for item in ranked] == [
        reranker_first.chunk_id,
        prompt_first.chunk_id,
    ]


def test_yes_no_answer_that_restates_question_is_retried() -> None:
    async def scenario() -> None:
        llm = SequentialFakeLLMProvider(
            LLMGenerationResult(
                content=(
                    '{"answer":"Nhan vien co duoc noi ve muc luong cua chinh minh",'
                    '"citations":["SOURCE_1"]}'
                ),
                model="fake",
                finish_reason="stop",
                prompt_tokens=1,
                completion_tokens=1,
                response_time_ms=1,
            ),
            LLMGenerationResult(
                content=(
                    '{"answer":"Co. Nhan vien duoc trao doi ve muc luong cua chinh minh.",'
                    '"citations":["SOURCE_1"]}'
                ),
                model="fake",
                finish_reason="stop",
                prompt_tokens=1,
                completion_tokens=1,
                response_time_ms=1,
            ),
        )

        service, _, _, _, resolved_llm, _, _ = make_service(
            retrieval=FakeRetrievalService(
                retrieval_result(
                    hit(
                        "Nhan vien duoc quyen biet va trao doi "
                        "thong tin ve muc luong cua chinh minh."
                    )
                )
            ),
            llm=llm,
        )

        result = await service.answer_question(
            current_user=user(),
            session_id=chat_session().id,
            question="Nhan vien co duoc noi ve muc luong cua chinh minh khong?",
        )

        assert resolved_llm.calls == 2
        assert result.grounding_status == GroundingStatus.ANSWERED
        assert result.assistant_message.content.startswith("Có.")

    run_async(scenario())


def test_salary_amount_range_is_not_retried_from_grade_label_as_unit() -> None:
    async def scenario() -> None:
        llm = SequentialFakeLLMProvider(
            LLMGenerationResult(
                content=(
                    '{"answer":"Head / Director co dai Base Salary tham khao '
                    '65 - 110 trieu dong.","citations":["SOURCE_1"]}'
                ),
                model="fake",
                finish_reason="stop",
                prompt_tokens=1,
                completion_tokens=1,
                response_time_ms=1,
            ),
            LLMGenerationResult(
                content="__NO_ANSWER__",
                model="fake",
                finish_reason="stop",
                prompt_tokens=1,
                completion_tokens=1,
                response_time_ms=1,
            ),
        )

        source_text = (
            "Grade Vi du chuc danh Dai Base Salary tham khao gross/thang\n"
            "N4 Senior Engineer / Senior Specialist 28 - 48 trieu dong\n"
            "N5 Tech Lead / Engineering Manager / Functional Manager "
            "42 - 70 trieu dong\n"
            "N6 Head / Director 65 - 110 trieu dong"
        )

        service, _, _, _, resolved_llm, _, _ = make_service(
            retrieval=FakeRetrievalService(retrieval_result(hit(source_text))),
            llm=llm,
        )

        result = await service.answer_question(
            current_user=user(),
            session_id=chat_session().id,
            question="Dai luong tham khao cua Head la bao nhieu?",
        )

        assert resolved_llm.calls == 1
        assert result.grounding_status == GroundingStatus.ANSWERED
        assert "65 - 110 trieu dong" in result.assistant_message.content

    run_async(scenario())


def test_salary_amount_range_with_grade_identifier_is_not_retried() -> None:
    async def scenario() -> None:
        llm = SequentialFakeLLMProvider(
            LLMGenerationResult(
                content=(
                    '{"claims":['
                    '{"claim_id":"CLAIM_1","answer":"Engineering Manager thuoc grade N5.",'
                    '"citations":["SOURCE_1"]},'
                    '{"claim_id":"CLAIM_2","answer":"Dai Base Salary tham khao la '
                    '42 - 70 trieu dong.","citations":["SOURCE_1"]}'
                    "]}"
                ),
                model="fake",
                finish_reason="stop",
                prompt_tokens=1,
                completion_tokens=1,
                response_time_ms=1,
            ),
            LLMGenerationResult(
                content="__NO_ANSWER__",
                model="fake",
                finish_reason="stop",
                prompt_tokens=1,
                completion_tokens=1,
                response_time_ms=1,
            ),
        )

        source_text = (
            "Grade Vi du chuc danh Dai Base Salary tham khao gross/thang\n"
            "N4 Senior Engineer / Senior Specialist 28 - 48 trieu dong\n"
            "N5 Tech Lead / Engineering Manager / Functional Manager "
            "42 - 70 trieu dong\n"
            "N6 Head / Director 65 - 110 trieu dong"
        )

        service, _, _, _, resolved_llm, _, _ = make_service(
            retrieval=FakeRetrievalService(retrieval_result(hit(source_text))),
            llm=llm,
        )

        result = await service.answer_question(
            current_user=user(),
            session_id=chat_session().id,
            question="Engineering Manager thuoc grade nao va dai luong bao nhieu?",
        )

        assert resolved_llm.calls == 1
        assert result.grounding_status == GroundingStatus.ANSWERED
        assert "N5" in result.assistant_message.content
        assert "42 - 70 trieu dong" in result.assistant_message.content

    run_async(scenario())


def test_yes_no_polarity_field_adds_vietnamese_prefix() -> None:
    async def scenario() -> None:
        llm = SequentialFakeLLMProvider(
            LLMGenerationResult(
                content=(
                    '{"answer":"Chinh sach khong cam nguoi lao dong trao doi '
                    'thong tin luong cua chinh minh.",'
                    '"polarity":"YES",'
                    '"citations":["SOURCE_1"]}'
                ),
                model="fake",
                finish_reason="stop",
                prompt_tokens=1,
                completion_tokens=1,
                response_time_ms=1,
            ),
        )

        service, _, _, _, resolved_llm, _, _ = make_service(
            retrieval=FakeRetrievalService(
                retrieval_result(
                    hit(
                        "Chinh sach khong cam nguoi lao dong trao doi "
                        "thong tin luong cua chinh minh."
                    )
                )
            ),
            llm=llm,
        )

        result = await service.answer_question(
            current_user=user(),
            session_id=chat_session().id,
            question=("Nhan vien co duoc noi ve muc luong cua chinh minh khong?"),
        )

        assert resolved_llm.calls == 1
        assert result.grounding_status == (GroundingStatus.ANSWERED)
        assert result.assistant_message.content.startswith("Có.")

    run_async(scenario())


def test_yes_no_question_restatement_is_retried() -> None:
    async def scenario() -> None:
        llm = SequentialFakeLLMProvider(
            LLMGenerationResult(
                content=(
                    '{"answer":"Nhan vien co duoc noi ve '
                    'muc luong cua chinh minh",'
                    '"polarity":"YES",'
                    '"citations":["SOURCE_1"]}'
                ),
                model="fake",
                finish_reason="stop",
                prompt_tokens=1,
                completion_tokens=1,
                response_time_ms=1,
            ),
            LLMGenerationResult(
                content=(
                    '{"answer":"Chinh sach khong cam nguoi lao dong trao doi '
                    'thong tin luong cua chinh minh.",'
                    '"polarity":"YES",'
                    '"citations":["SOURCE_1"]}'
                ),
                model="fake",
                finish_reason="stop",
                prompt_tokens=1,
                completion_tokens=1,
                response_time_ms=1,
            ),
        )

        service, _, _, _, resolved_llm, _, _ = make_service(
            retrieval=FakeRetrievalService(
                retrieval_result(
                    hit(
                        "Chinh sach khong cam nguoi lao dong trao doi "
                        "thong tin luong cua chinh minh."
                    )
                )
            ),
            llm=llm,
        )

        result = await service.answer_question(
            current_user=user(),
            session_id=chat_session().id,
            question=("Nhan vien co duoc noi ve muc luong cua chinh minh khong?"),
        )

        assert resolved_llm.calls == 2
        assert result.grounding_status == (GroundingStatus.ANSWERED)
        assert result.assistant_message.content.startswith("Có.")

    run_async(scenario())


def test_focused_retry_requirements_returns_empty_string_when_no_requirement() -> None:
    requirements = _focused_retry_requirements(
        context=(
            "<retrieved_context>\n"
            "Employees may discuss their own salary information.\n"
            "</retrieved_context>"
        ),
        grounding_question=("Nhan vien co duoc noi ve muc luong cua chinh minh khong?"),
    )

    assert requirements == ""


def test_yes_no_positive_negation_is_canonicalized_without_retry() -> None:
    async def scenario() -> None:
        llm = SequentialFakeLLMProvider(
            LLMGenerationResult(
                content=(
                    '{"answer":"Chinh sach khong cam nguoi lao dong '
                    'trao doi thong tin luong cua chinh minh.",'
                    '"citations":["SOURCE_1"]}'
                ),
                model="fake",
                finish_reason="stop",
                prompt_tokens=1,
                completion_tokens=1,
                response_time_ms=1,
            ),
        )

        source_text = (
            "Nhan vien khong duoc truy cap, sao chep hoac "
            "phat tan du lieu luong cua nguoi khac neu khong "
            "co phe duyet. "
            "Chinh sach khong cam nguoi lao dong su dung, "
            "trao doi hoac cung cap thong tin luong cua "
            "chinh minh khi thuc hien quyen hop phap."
        )

        service, _, _, _, resolved_llm, _, _ = make_service(
            retrieval=FakeRetrievalService(retrieval_result(hit(source_text))),
            llm=llm,
        )

        result = await service.answer_question(
            current_user=user(),
            session_id=chat_session().id,
            question=("Nhan vien co duoc noi ve muc luong cua chinh minh khong?"),
        )

        assert resolved_llm.calls == 1
        assert result.grounding_status == (GroundingStatus.ANSWERED)
        assert result.assistant_message.content.startswith("Có.")

    run_async(scenario())


def test_yes_no_negative_clause_is_canonicalized_without_retry() -> None:
    async def scenario() -> None:
        llm = SequentialFakeLLMProvider(
            LLMGenerationResult(
                content=(
                    '{"answer":"Thong tin noi dung tu van '
                    'khong duoc chuyen cho quan ly.",'
                    '"citations":["SOURCE_1"]}'
                ),
                model="fake",
                finish_reason="stop",
                prompt_tokens=1,
                completion_tokens=1,
                response_time_ms=1,
            ),
        )

        service, _, _, _, resolved_llm, _, _ = make_service(
            retrieval=FakeRetrievalService(
                retrieval_result(
                    hit(
                        "Suc khoe tinh than - EAP. "
                        "Thong tin noi dung tu van khong duoc "
                        "chuyen cho quan ly; cong ty chi nhan "
                        "du lieu tong hop khong dinh danh."
                    )
                )
            ),
            llm=llm,
        )

        result = await service.answer_question(
            current_user=user(),
            session_id=chat_session().id,
            question=("EAP co gui noi dung tu van cho quan ly khong?"),
        )

        assert resolved_llm.calls == 1
        assert result.grounding_status == (GroundingStatus.ANSWERED)
        assert result.assistant_message.content.startswith("Không.")

    run_async(scenario())


def test_yes_no_sample_question_alone_is_not_supporting_evidence() -> None:
    async def scenario() -> None:
        llm = FakeLLMProvider(
            LLMGenerationResult(
                content=(
                    '{"answer":"Thong tin tu van khong duoc '
                    'chuyen cho quan ly.",'
                    '"polarity":"NO",'
                    '"citations":["SOURCE_1"]}'
                ),
                model="fake",
                finish_reason="stop",
                prompt_tokens=1,
                completion_tokens=1,
                response_time_ms=1,
            )
        )

        service, _, _, _, _, _, _ = make_service(
            retrieval=FakeRetrievalService(
                retrieval_result(
                    hit("B. Cau hoi mau\nEAP co gui noi dung tu van cho quan ly khong?")
                )
            ),
            llm=llm,
        )

        result = await service.answer_question(
            current_user=user(),
            session_id=chat_session().id,
            question=("EAP co gui noi dung tu van cho quan ly khong?"),
        )

        assert result.grounding_status == (GroundingStatus.NO_ANSWER)

    run_async(scenario())


def test_yes_no_self_salary_uses_relevant_clause_across_pdf_line_wraps() -> None:
    async def scenario() -> None:
        llm = SequentialFakeLLMProvider(
            LLMGenerationResult(
                content=(
                    '{"answer":"Nguoi lao dong duoc trao doi '
                    'thong tin luong cua chinh minh.",'
                    '"polarity":"YES",'
                    '"citations":["SOURCE_1"]}'
                ),
                model="fake",
                finish_reason="stop",
                prompt_tokens=1,
                completion_tokens=1,
                response_time_ms=1,
            ),
        )

        source_text = (
            "Luong la du lieu nhan su nhay cam nhung "
            "khong cam nhan\n"
            "vien noi ve luong cua chinh minh.\n"
            "2. Chia se thong tin luong\n"
            "• Nhan vien khong duoc truy cap, sao chep "
            "hoac phat tan du lieu luong cua nguoi khac "
            "neu khong co phe duyet.\n"
            "• Chinh sach khong cam nguoi lao dong "
            "su dung, trao doi hoac cung cap thong tin "
            "luong cua chinh\n"
            "minh khi thuc hien quyen hop phap."
        )

        service, _, _, _, resolved_llm, _, _ = make_service(
            retrieval=FakeRetrievalService(retrieval_result(hit(source_text))),
            llm=llm,
        )

        result = await service.answer_question(
            current_user=user(),
            session_id=chat_session().id,
            question=("Nhan vien co duoc noi ve muc luong cua chinh minh khong?"),
        )

        assert resolved_llm.calls == 1
        assert result.grounding_status == GroundingStatus.ANSWERED
        assert result.assistant_message.content.startswith("Có.")

    run_async(scenario())


def test_scoped_policy_polarity_retry_receives_source_constrained_feedback() -> None:
    async def scenario() -> None:
        llm = SequentialFakeLLMProvider(
            LLMGenerationResult(
                content=(
                    '{"answer":"No, employees are prohibited from discussing their own records.",'
                    '"polarity":"NO","citations":["SOURCE_1"]}'
                ),
                model="fake",
                finish_reason="stop",
                prompt_tokens=1,
                completion_tokens=1,
                response_time_ms=1,
            ),
            LLMGenerationResult(
                content=(
                    '{"answer":"The policy does not prohibit employees from '
                    'discussing their own records.",'
                    '"polarity":"YES","citations":["SOURCE_1"]}'
                ),
                model="fake",
                finish_reason="stop",
                prompt_tokens=1,
                completion_tokens=1,
                response_time_ms=1,
            ),
        )
        service, _, _, _, resolved_llm, _, _ = make_service(
            retrieval=FakeRetrievalService(
                retrieval_result(
                    hit(
                        "The policy prohibits employees from discussing another "
                        "employee's records. "
                        "The policy does not prohibit employees from discussing their own records."
                    )
                )
            ),
            llm=llm,
        )

        result = await service.answer_question(
            current_user=user(),
            session_id=chat_session().id,
            question="Can an employee discuss their own records?",
        )

        retry_prompt = resolved_llm.message_history[1][-1].content
        assert resolved_llm.calls == 2
        assert len(resolved_llm.message_history[1]) == 2
        assert retry_prompt.startswith("RESOLVED QUESTION")
        assert "effective_relation = NON_PROHIBITORY" in retry_prompt
        assert "NON_PROHIBITORY means that the policy does not prohibit" in retry_prompt
        assert "allowed_source = SOURCE_1" in retry_prompt
        assert '"citations":["SOURCE_1"]' in retry_prompt
        assert '"polarity"' not in retry_prompt
        assert "FAILURE DIMENSION" not in retry_prompt
        assert "CONTRADICTION STATUS" not in retry_prompt
        assert "GOVERNING PREDICATE" not in retry_prompt
        assert "NEGATED" not in retry_prompt
        assert "VALIDATED POLARITY" not in retry_prompt
        assert "PREVIOUS ATTEMPT STATUS" not in retry_prompt
        assert "another employee's records" not in retry_prompt
        assert "employees are prohibited from discussing their own records" not in retry_prompt
        assert result.grounding_status == GroundingStatus.ANSWERED

    run_async(scenario())


def test_scoped_policy_repair_keeps_prohibitory_target_negative() -> None:
    async def scenario() -> None:
        llm = SequentialFakeLLMProvider(
            LLMGenerationResult(
                content=(
                    '{"answer":"Yes. Employees may discuss their own records.",'
                    '"polarity":"YES","citations":["SOURCE_1"]}'
                ),
                model="fake",
                finish_reason="stop",
                prompt_tokens=1,
                completion_tokens=1,
                response_time_ms=1,
            ),
            LLMGenerationResult(
                content=(
                    '{"answer":"Employees are prohibited from discussing their own records.",'
                    '"polarity":"NO","citations":["SOURCE_1"]}'
                ),
                model="fake",
                finish_reason="stop",
                prompt_tokens=1,
                completion_tokens=1,
                response_time_ms=1,
            ),
        )
        service, _, _, _, resolved_llm, _, _ = make_service(
            retrieval=FakeRetrievalService(
                retrieval_result(
                    hit("The policy prohibits employees from discussing their own records.")
                )
            ),
            llm=llm,
        )

        result = await service.answer_question(
            current_user=user(),
            session_id=chat_session().id,
            question="Can an employee discuss their own records?",
        )

        retry_prompt = resolved_llm.message_history[1][-1].content
        assert "effective_relation = PROHIBITORY" in retry_prompt
        assert "PROHIBITORY means that the policy prohibits" in retry_prompt
        assert "VALIDATED POLARITY" not in retry_prompt
        assert result.grounding_status == GroundingStatus.ANSWERED
        assert result.assistant_message.content.startswith("No.")

    run_async(scenario())


def test_scoped_policy_repair_keeps_not_permitted_target_negative() -> None:
    async def scenario() -> None:
        llm = SequentialFakeLLMProvider(
            LLMGenerationResult(
                content=(
                    '{"answer":"Yes. Employees may discuss their own records.",'
                    '"polarity":"YES","citations":["SOURCE_1"]}'
                ),
                model="fake",
                finish_reason="stop",
                prompt_tokens=1,
                completion_tokens=1,
                response_time_ms=1,
            ),
            LLMGenerationResult(
                content=(
                    '{"answer":"Employees are not permitted to discuss their own records.",'
                    '"polarity":"NO","citations":["SOURCE_1"]}'
                ),
                model="fake",
                finish_reason="stop",
                prompt_tokens=1,
                completion_tokens=1,
                response_time_ms=1,
            ),
        )
        service, _, _, _, resolved_llm, _, _ = make_service(
            retrieval=FakeRetrievalService(
                retrieval_result(
                    hit("The policy does not permit employees to discuss their own records.")
                )
            ),
            llm=llm,
        )

        result = await service.answer_question(
            current_user=user(),
            session_id=chat_session().id,
            question="Can an employee discuss their own records?",
        )

        retry_prompt = resolved_llm.message_history[1][-1].content
        assert "effective_relation = NOT_PERMITTED" in retry_prompt
        assert "NOT_PERMITTED means that the policy does not permit" in retry_prompt
        assert "VALIDATED POLARITY" not in retry_prompt
        assert result.grounding_status == GroundingStatus.ANSWERED
        assert result.assistant_message.content.startswith("No.")

    run_async(scenario())


def test_scoped_policy_repair_isolates_other_target_from_adjacent_own_permission() -> None:
    async def scenario() -> None:
        llm = SequentialFakeLLMProvider(
            LLMGenerationResult(
                content=(
                    '{"answer":"Yes. Employees may discuss another employee records.",'
                    '"polarity":"YES","citations":["SOURCE_1"]}'
                ),
                model="fake",
                finish_reason="stop",
                prompt_tokens=1,
                completion_tokens=1,
                response_time_ms=1,
            ),
            LLMGenerationResult(
                content=(
                    '{"answer":"Employees are prohibited from discussing another '
                    'employee records.",'
                    '"polarity":"NO","citations":["SOURCE_1"]}'
                ),
                model="fake",
                finish_reason="stop",
                prompt_tokens=1,
                completion_tokens=1,
                response_time_ms=1,
            ),
        )
        service, _, _, _, resolved_llm, _, _ = make_service(
            retrieval=FakeRetrievalService(
                retrieval_result(
                    hit(
                        "The policy does not prohibit employees from discussing their own records. "
                        "The policy prohibits employees from discussing another employee records."
                    )
                )
            ),
            llm=llm,
        )

        result = await service.answer_question(
            current_user=user(),
            session_id=chat_session().id,
            question="Can an employee discuss another employee records?",
        )

        retry_prompt = resolved_llm.message_history[1][-1].content
        assert "scope = OTHER" in retry_prompt
        assert "effective_relation = PROHIBITORY" in retry_prompt
        assert "their own records" not in retry_prompt
        assert result.grounding_status == GroundingStatus.ANSWERED

    run_async(scenario())


def test_wrong_scope_scoped_policy_repairs_fall_back_to_validated_source_clause() -> None:
    async def scenario() -> None:
        initial = LLMGenerationResult(
            content=(
                '{"answer":"No. Employees are prohibited from discussing their own records.",'
                '"polarity":"NO","citations":["SOURCE_1"]}'
            ),
            model="fake",
            finish_reason="stop",
            prompt_tokens=1,
            completion_tokens=1,
            response_time_ms=1,
        )
        wrong_scope = LLMGenerationResult(
            content=(
                '{"answer":"No. Employees are prohibited from discussing another '
                'employee records.",'
                '"polarity":"NO","citations":["SOURCE_1"]}'
            ),
            model="fake",
            finish_reason="stop",
            prompt_tokens=1,
            completion_tokens=1,
            response_time_ms=1,
        )
        llm = SequentialFakeLLMProvider(initial, wrong_scope, wrong_scope)
        service, _, _, _, resolved_llm, _, _ = make_service(
            retrieval=FakeRetrievalService(
                retrieval_result(
                    hit("The policy does not prohibit employees from discussing their own records.")
                )
            ),
            llm=llm,
        )

        result = await service.answer_question(
            current_user=user(),
            session_id=chat_session().id,
            question="Can an employee discuss their own records?",
        )

        assert resolved_llm.calls == 3
        assert result.grounding_status == GroundingStatus.ANSWERED
        assert "another employee" not in result.assistant_message.content

    run_async(scenario())


def test_unsupported_scoped_policy_target_preserves_no_answer() -> None:
    async def scenario() -> None:
        unsupported = LLMGenerationResult(
            content=(
                '{"answer":"Yes. Employees may discuss their own records.",'
                '"polarity":"YES","citations":["SOURCE_1"]}'
            ),
            model="fake",
            finish_reason="stop",
            prompt_tokens=1,
            completion_tokens=1,
            response_time_ms=1,
        )
        llm = SequentialFakeLLMProvider(unsupported, unsupported, unsupported)
        service, _, _, _, resolved_llm, _, _ = make_service(
            retrieval=FakeRetrievalService(
                retrieval_result(hit("The policy describes retention of employee records."))
            ),
            llm=llm,
        )

        result = await service.answer_question(
            current_user=user(),
            session_id=chat_session().id,
            question="Can an employee discuss their own records?",
        )

        assert resolved_llm.calls == 3
        assert all(
            "AUTHORITATIVE TARGET PROPOSITION" not in messages[-1].content
            for messages in resolved_llm.message_history[1:]
        )
        assert result.grounding_status == GroundingStatus.NO_ANSWER

    run_async(scenario())


def test_repeated_scoped_policy_polarity_contradiction_uses_validated_source_clause() -> None:
    async def scenario() -> None:
        wrong = LLMGenerationResult(
            content=(
                '{"answer":"No, employees are prohibited from discussing their own records.",'
                '"polarity":"NO","citations":["SOURCE_1"]}'
            ),
            model="fake",
            finish_reason="stop",
            prompt_tokens=1,
            completion_tokens=1,
            response_time_ms=1,
        )
        llm = SequentialFakeLLMProvider(wrong, wrong, wrong)
        service, _, _, _, resolved_llm, _, _ = make_service(
            retrieval=FakeRetrievalService(
                retrieval_result(
                    hit("The policy does not prohibit employees from discussing their own records.")
                )
            ),
            llm=llm,
        )

        result = await service.answer_question(
            current_user=user(),
            session_id=chat_session().id,
            question="Can an employee discuss their own records?",
        )

        assert resolved_llm.calls == 3
        assert result.grounding_status == GroundingStatus.ANSWERED
        assert result.assistant_message.content.startswith("Yes.")
        final_repair_prompt = resolved_llm.message_history[2][-1].content
        assert "AUTHORITATIVE TARGET PROPOSITION" in final_repair_prompt
        assert "FAILURE DIMENSION" not in final_repair_prompt
        assert "PREVIOUS ATTEMPT STATUS" not in final_repair_prompt
        assert (
            "employees are prohibited from discussing their own records" not in final_repair_prompt
        )

    run_async(scenario())


def test_supported_yes_no_answer_uses_validated_evidence_polarity() -> None:
    async def scenario() -> None:
        llm = SequentialFakeLLMProvider(
            LLMGenerationResult(
                content=(
                    '{"answer":"Noi dung tu van EAP '
                    "duoc bao mat va khong chia se "
                    'voi quan ly.",'
                    '"citations":["SOURCE_1"]}'
                ),
                model="fake",
                finish_reason="stop",
                prompt_tokens=1,
                completion_tokens=1,
                response_time_ms=1,
            ),
        )

        source_text = (
            "Suc khoe tinh than - EAP. "
            "Thong tin noi dung tu van khong duoc "
            "chuyen cho quan ly; cong ty chi nhan "
            "du lieu tong hop khong dinh danh."
        )

        service, _, _, _, resolved_llm, _, _ = make_service(
            retrieval=FakeRetrievalService(retrieval_result(hit(source_text))),
            llm=llm,
        )

        result = await service.answer_question(
            current_user=user(),
            session_id=chat_session().id,
            question=("EAP co gui noi dung tu van cho quan ly khong?"),
        )

        assert resolved_llm.calls == 1
        assert result.grounding_status == GroundingStatus.ANSWERED
        assert result.assistant_message.content.startswith("Không.")

    run_async(scenario())


def test_yes_no_polarity_nonpolar_prefix_does_not_match_longer_word() -> None:
    from app.services.claim_evidence_validation_service import (
        infer_yes_no_polarity,
    )

    assert infer_yes_no_polarity("Noi dung khong chia se voi quan ly.") == "NO"

    assert infer_yes_no_polarity("Khong chi bao mat ma con ma hoa du lieu.") is None


class SampleQuestionFirstReranker:
    async def rerank(self, *, query: str, hits, top_k: int):  # noqa: ANN001
        sample_hits = tuple(item for item in hits if "Cau hoi mau" in item.text)
        other_hits = tuple(item for item in hits if "Cau hoi mau" not in item.text)
        return (*sample_hits, *other_hits)[:top_k]


def test_prompt_source_order_uses_answer_quality_after_reranker_sample_hit() -> None:
    async def scenario() -> None:
        sample = replace(
            hit("B. Cau hoi mau\nNhan vien co duoc noi ve muc luong cua chinh minh khong?"),
            chunk_id=UUID("00000000-0000-0000-0000-000000000301"),
            chunk_index=0,
            hybrid_score=2.0,
        )
        direct = replace(
            hit(
                "Chia se thong tin luong\n"
                "Chinh sach khong cam nguoi lao dong su dung, "
                "trao doi hoac cung cap thong tin luong cua chinh minh "
                "khi thuc hien quyen hop phap."
            ),
            chunk_id=UUID("00000000-0000-0000-0000-000000000302"),
            chunk_index=1,
            hybrid_score=0.5,
        )
        llm = FakeLLMProvider(
            LLMGenerationResult(
                content=(
                    '{"answer":"Chinh sach khong cam nguoi lao dong '
                    'trao doi thong tin luong cua chinh minh.",'
                    '"polarity":"YES",'
                    '"citations":["SOURCE_1"]}'
                ),
                model="fake",
                finish_reason="stop",
                prompt_tokens=1,
                completion_tokens=1,
                response_time_ms=1,
            )
        )
        service, _, _, _, resolved_llm, _, _ = make_service(
            retrieval=FakeRetrievalService(retrieval_result(sample, direct)),
            llm=llm,
            settings_obj=settings(
                chat_retrieval_top_k=4,
                citation_max_sources_per_answer=4,
                reranker_enabled=True,
                reranker_provider="heuristic",
                reranker_top_k=2,
                reranker_candidate_k=4,
            ),
            retrieval_reranker=SampleQuestionFirstReranker(),
        )

        result = await service.answer_question(
            current_user=user(),
            session_id=chat_session().id,
            question="Nhan vien co duoc noi ve muc luong cua chinh minh khong?",
        )

        prompt = resolved_llm.messages[1].content
        assert prompt.index("Chinh sach khong cam") < prompt.index("Cau hoi mau")
        assert result.grounding_status == GroundingStatus.ANSWERED
        assert result.assistant_message.content.startswith("Có.")

    run_async(scenario())


def _fake_generation(content: str) -> LLMGenerationResult:
    return LLMGenerationResult(
        content=content,
        model="fake",
        finish_reason="stop",
        prompt_tokens=1,
        completion_tokens=1,
        response_time_ms=1,
    )


REFUSAL_SOURCE = (
    "Quy trinh van hanh noi hoi.\n"
    "Nhat ky van hanh bat thuong phai duoc ky su truong doi chieu truoc khi ket luan su co.\n"
)
REFUSAL_QUESTION = "Quy trinh ban giao noi hoi yeu cau ky su lam gi truoc khi nghi ca?"


def _refusal_service(*generations: str, **overrides: Any) -> tuple[Any, Any]:
    llm = SequentialFakeLLMProvider(*(_fake_generation(content) for content in generations))
    service, _, _, _, resolved_llm, _, _ = make_service(
        retrieval=FakeRetrievalService(retrieval_result(hit(REFUSAL_SOURCE))),
        llm=llm,
        settings_obj=settings(**overrides),
    )
    return service, resolved_llm


def test_deterministic_repair_runs_after_a_refusal_when_the_flag_is_on() -> None:
    async def scenario() -> None:
        service, _ = _refusal_service("__NO_ANSWER__", rag_repair_after_llm_refusal_enabled=True)

        result = await service.answer_question(
            current_user=user(), session_id=chat_session().id, question=REFUSAL_QUESTION
        )

        assert result.grounding_status == GroundingStatus.ANSWERED
        assert "doi chieu" in result.assistant_message.content

    run_async(scenario())


def test_refusal_stops_the_deterministic_repair_when_the_flag_is_off() -> None:
    async def scenario() -> None:
        service, llm = _refusal_service("__NO_ANSWER__", rag_repair_after_llm_refusal_enabled=False)

        result = await service.answer_question(
            current_user=user(), session_id=chat_session().id, question=REFUSAL_QUESTION
        )

        assert result.grounding_status == GroundingStatus.NO_ANSWER
        assert llm.calls == 2

    run_async(scenario())


def test_rejected_llm_answer_keeps_the_deterministic_repair_when_the_flag_is_off() -> None:
    async def scenario() -> None:
        service, _ = _refusal_service(
            '{"answer":"Khong co quy dinh nao ve viec nay ca.","citations":["SOURCE_9"]}',
            rag_repair_after_llm_refusal_enabled=False,
        )

        result = await service.answer_question(
            current_user=user(), session_id=chat_session().id, question=REFUSAL_QUESTION
        )

        assert result.grounding_status == GroundingStatus.ANSWERED
        assert "doi chieu" in result.assistant_message.content

    run_async(scenario())


def test_refusal_on_an_earlier_attempt_also_blocks_the_repair_when_the_flag_is_off() -> None:
    async def scenario() -> None:
        service, _ = _refusal_service(
            "__NO_ANSWER__",
            '{"answer":"Khong co quy dinh nao ve viec nay ca.","citations":["SOURCE_9"]}',
            rag_repair_after_llm_refusal_enabled=False,
        )

        result = await service.answer_question(
            current_user=user(), session_id=chat_session().id, question=REFUSAL_QUESTION
        )

        assert result.grounding_status == GroundingStatus.NO_ANSWER

    run_async(scenario())


UNIT_SOURCE = "Quy dinh kiem dinh. Phi kiem dinh lai la 3 trieu dong moi lan."
UNIT_QUESTION = "Khong dong y voi ket luan kiem dinh thi don vi co bao nhieu ngay de phan doi?"


def _unit_service(content: str = "__NO_ANSWER__", **overrides: Any) -> Any:
    service, _, _, _, _, _, _ = make_service(
        retrieval=FakeRetrievalService(retrieval_result(hit(UNIT_SOURCE))),
        llm=FakeLLMProvider(_fake_generation(content)),
        settings_obj=settings(**overrides),
    )
    return service


def test_money_value_answers_a_question_about_days_when_the_guard_is_off(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        question_analysis,
        "get_settings",
        lambda: SimpleNamespace(
            rag_answer_unit_guard_enabled=False, rag_question_person_cues_enabled=False
        ),
    )

    async def scenario() -> None:
        service = _unit_service(rag_answer_unit_guard_enabled=False)
        result = await service.answer_question(
            current_user=user(), session_id=chat_session().id, question=UNIT_QUESTION
        )

        assert result.grounding_status == GroundingStatus.ANSWERED
        assert "3 trieu" in result.assistant_message.content

    run_async(scenario())


def test_unit_guard_rejects_a_money_value_for_a_question_about_days() -> None:
    async def scenario() -> None:
        service = _unit_service(rag_answer_unit_guard_enabled=True)

        result = await service.answer_question(
            current_user=user(), session_id=chat_session().id, question=UNIT_QUESTION
        )

        assert result.grounding_status == GroundingStatus.NO_ANSWER

    run_async(scenario())


def test_unit_guard_keeps_an_answer_with_the_unit_asked_for() -> None:
    async def scenario() -> None:
        service, _, _, _, _, _, _ = make_service(
            retrieval=FakeRetrievalService(
                retrieval_result(hit("Don vi co 10 ngay de phan doi ket luan kiem dinh."))
            ),
            llm=FakeLLMProvider(
                _fake_generation(
                    '{"answer":"Don vi co 10 ngay de phan doi.","citations":["SOURCE_1"]}'
                )
            ),
            settings_obj=settings(rag_answer_unit_guard_enabled=True),
        )

        result = await service.answer_question(
            current_user=user(), session_id=chat_session().id, question=UNIT_QUESTION
        )

        assert result.grounding_status == GroundingStatus.ANSWERED
        assert "10 ngay" in result.assistant_message.content

    run_async(scenario())


def _reselect_registry() -> PromptSourceRegistry:
    def prompt_source(index: int, text: str) -> PromptSource:
        return PromptSource(
            marker=f"[SOURCE_{index}]",
            source_type=CitationSourceType.INTERNAL,
            document_title="Document",
            text=text,
            page_numbers=(1,),
            start_page=1,
            end_page=1,
            hybrid_score=1.0,
            chunk_id=UUID(int=100 + index),
            document_id=UUID(int=200 + index),
        )

    return PromptSourceRegistry(
        sources=(
            prompt_source(1, "Muc luc phan mem cua kho thiet bi."),
            prompt_source(
                2, "Phan mem Luu Tru dung de ghi ton kho. Cong ty Hoang Minh Digital Technology."
            ),
        )
    )


RESELECT_QUESTION = "Don vi nao cung cap phan mem Luu Tru?"
RESELECT_OUTPUT = (
    '{"answer":"Phan mem Luu Tru do cong ty Hoang Minh Digital Technology cung cap.",'
    '"citations":["SOURCE_1"]}'
)


async def _draft_for_rejected_answer(**overrides: Any) -> Any:
    service, _, _, _, _, _, _ = make_service(settings_obj=settings(**overrides))
    return await service._draft_from_generation(
        _fake_generation(RESELECT_OUTPUT),
        source_registry=_reselect_registry(),
        current_user=user(),
        grounding_question=RESELECT_QUESTION,
    )


def test_rejected_answer_moves_to_a_source_with_a_weak_signal_by_default() -> None:
    draft = asyncio.run(_draft_for_rejected_answer())

    assert draft.grounding_status == GroundingStatus.ANSWERED


def test_rejected_answer_needs_strong_support_to_move_when_the_flag_is_on() -> None:
    with pytest.raises(CitationValidationFailedApplicationError):
        asyncio.run(_draft_for_rejected_answer(rag_reselect_requires_strong_support_enabled=True))


def test_reselection_is_counted_with_the_strong_support_flag_off() -> None:
    GLOBAL_METRICS.reset()

    asyncio.run(_draft_for_rejected_answer())

    # Every other branch stays at 0.
    assert GLOBAL_METRICS.answer_branch_counts() == {
        **dict.fromkeys(ANSWER_BRANCHES, 0),
        "reselect_after_rejection": 1,
        "reselect_guard_would_change": 1,
    }
    GLOBAL_METRICS.reset()


def test_reselection_guard_is_not_counted_when_the_source_holds_the_answer() -> None:
    GLOBAL_METRICS.reset()
    first, second = _reselect_registry().sources
    registry = PromptSourceRegistry(
        sources=(
            first,
            replace(
                second, text="Phan mem Luu Tru do cong ty Hoang Minh Digital Technology cung cap."
            ),
        )
    )

    async def scenario() -> None:
        service, _, _, _, _, _, _ = make_service(settings_obj=settings())
        await service._draft_from_generation(
            _fake_generation(RESELECT_OUTPUT),
            source_registry=registry,
            current_user=user(),
            grounding_question=RESELECT_QUESTION,
        )

    asyncio.run(scenario())

    # Every other branch stays at 0.
    assert GLOBAL_METRICS.answer_branch_counts() == {
        **dict.fromkeys(ANSWER_BRANCHES, 0),
        "reselect_after_rejection": 1,
        "reselect_guard_would_change": 0,
    }
    GLOBAL_METRICS.reset()


SIDE_FACT_ANSWER = (
    "Máy in được đặt ở 3 tầng của tòa nhà văn phòng chính. "
    "Không có thông tin về hãng sản xuất máy in."
)
SIDE_FACT_QUESTION = "Máy in do hãng nào sản xuất?"


async def _draft_for_side_fact(**overrides: Any) -> Any:
    service, _, _, _, _, _, _ = make_service(settings_obj=settings(**overrides))
    return await service._draft_from_generation(
        _fake_generation(
            json.dumps({"answer": SIDE_FACT_ANSWER, "citations": ["SOURCE_2"]}, ensure_ascii=False)
        ),
        source_registry=_reselect_registry(),
        current_user=user(),
        grounding_question=SIDE_FACT_QUESTION,
    )


def test_refusal_with_a_side_fact_becomes_no_answer_when_the_flag_is_on() -> None:
    draft = asyncio.run(_draft_for_side_fact(rag_partial_refusal_no_answer_enabled=True))

    assert draft.grounding_status == GroundingStatus.NO_ANSWER
    assert draft.llm_refused is True


@pytest.mark.parametrize(
    ("question", "answer", "omits"),
    [
        (SIDE_FACT_QUESTION, SIDE_FACT_ANSWER, True),
        ("Phí đổi thẻ là bao nhiêu?", "Phí đổi thẻ là 2 triệu đồng. Không nêu hạn nộp.", False),
        ("Phí đổi thẻ là bao nhiêu?", "Phí đổi thẻ là 2 triệu đồng.", False),
    ],
)
def test_refusal_is_only_counted_when_it_names_what_the_answer_omits(
    question: str, answer: str, omits: bool
) -> None:
    assert _refusal_names_what_the_answer_omits(question=question, answer=answer) is omits


def test_refusal_with_a_side_fact_goes_on_to_validation_when_the_flag_is_off() -> None:
    # Without the flag the early refusal does not fire; the side fact then fails validation.
    with pytest.raises(CitationValidationFailedApplicationError):
        asyncio.run(_draft_for_side_fact(rag_partial_refusal_no_answer_enabled=False))


# FIX 3a: invented policy texts and questions; none comes from a dev or held-out set.
def _registry(*texts: str) -> PromptSourceRegistry:
    return PromptSourceRegistry(
        sources=tuple(
            PromptSource(
                marker=f"[SOURCE_{index}]",
                source_type=CitationSourceType.INTERNAL,
                document_title="Document",
                text=text,
                page_numbers=(1,),
                start_page=1,
                end_page=1,
                hybrid_score=1.0,
                chunk_id=UUID(int=300 + index),
                document_id=UUID(int=400 + index),
            )
            for index, text in enumerate(texts, start=1)
        )
    )


BADGE_QUESTION = "Thẻ ra vào được cấp lại trong bao lâu?"
BADGE_ANSWER = (
    "Thẻ ra vào do phòng hành chính quản lý. Thời gian cấp lại thẻ không được nêu trong tài liệu."
)


@pytest.mark.parametrize(
    ("question", "answer"),
    [
        (BADGE_QUESTION, BADGE_ANSWER),
        (
            "The ra vao duoc cap lai trong bao lau?",
            "The ra vao do phong hanh chinh quan ly. Thoi gian cap lai the khong de cap.",
        ),
        (
            "Who signs the visitor badge?",
            "The badge is printed at reception. Who signs the visitor badge is not specified.",
        ),
    ],
)
def test_extended_refusal_phrases_are_recognised_in_all_three_forms(
    question: str, answer: str
) -> None:
    assert _refusal_names_what_the_answer_omits(question=question, answer=answer) is False
    assert (
        _refusal_names_what_the_answer_omits(
            question=question, answer=answer, extended_phrases=True
        )
        is True
    )


def test_extended_refusal_turns_the_side_fact_into_no_answer_and_is_counted() -> None:
    GLOBAL_METRICS.reset()

    async def scenario() -> Any:
        service, _, _, _, _, _, _ = make_service(
            settings_obj=settings(rag_refusal_phrases_extended_enabled=True)
        )
        return await service._draft_from_generation(
            _fake_generation(
                json.dumps({"answer": BADGE_ANSWER, "citations": ["SOURCE_1"]}, ensure_ascii=False)
            ),
            source_registry=_registry("Thẻ ra vào do phòng hành chính quản lý."),
            current_user=user(),
            grounding_question=BADGE_QUESTION,
        )

    draft = asyncio.run(scenario())

    assert draft.grounding_status == GroundingStatus.NO_ANSWER
    assert GLOBAL_METRICS.answer_branch_counts()["refusal_phrase_extended"] == 1
    GLOBAL_METRICS.reset()


UNIFORM_QUESTION = "Nhân viên kho phải mặc loại áo nào?"
UNIFORM_ANSWER = "Nhân viên kho phải đội mũ bảo hộ."


def test_answer_without_the_asked_phrase_in_its_evidence_becomes_no_answer() -> None:
    GLOBAL_METRICS.reset()

    async def scenario() -> Any:
        service, _, _, _, _, _, _ = make_service(
            # M1a on its own: the responsiveness stop (on by default) would raise instead.
            settings_obj=settings(
                rag_question_head_in_evidence_enabled=True,
                rag_responsiveness_block_terminal_enabled=False,
            )
        )
        return await service._draft_from_generation(
            _fake_generation(
                json.dumps(
                    {"answer": UNIFORM_ANSWER, "citations": ["SOURCE_1"]}, ensure_ascii=False
                )
            ),
            source_registry=_registry("Quy định kho. Nhân viên kho phải đội mũ bảo hộ."),
            current_user=user(),
            grounding_question=UNIFORM_QUESTION,
        )

    draft = asyncio.run(scenario())

    assert draft.grounding_status == GroundingStatus.NO_ANSWER
    assert GLOBAL_METRICS.answer_branch_counts()["question_head_missing"] == 1
    GLOBAL_METRICS.reset()


class _FixedEmbeddings:
    """Query and passage vectors chosen by the test, so the cosine is known."""

    def __init__(self, query: tuple[float, ...], passage: tuple[float, ...]) -> None:
        self.query, self.passage = query, passage

    def embed_query(self, text: str) -> Any:
        return SimpleNamespace(values=self.query)

    def embed_passages(self, texts: Any) -> Any:
        return SimpleNamespace(vectors=[SimpleNamespace(values=self.passage)])


@pytest.mark.parametrize(
    ("passage", "addresses", "counted"),
    [((1.0, 0.0), True, 0), ((0.6, 0.8), False, 1)],  # cosine 1.0 and 0.6 against 0.85
)
def test_similarity_check_compares_the_question_with_the_supporting_sentence(
    passage: tuple[float, ...], addresses: bool, counted: int
) -> None:
    GLOBAL_METRICS.reset()
    service, _, _, retrieval, _, _, _ = make_service(
        settings_obj=settings(rag_question_evidence_similarity_enabled=True)
    )
    retrieval.semantic_retrieval_service = SimpleNamespace(
        embedding_provider=_FixedEmbeddings((1.0, 0.0), passage)
    )

    result = asyncio.run(
        service._answer_addresses_question(
            question=UNIFORM_QUESTION,
            answer=UNIFORM_ANSWER,
            source_registry=_registry("Quy định kho. Nhân viên kho phải đội mũ bảo hộ."),
            cited_source_labels=("SOURCE_1",),
        )
    )

    assert result is addresses
    assert GLOBAL_METRICS.answer_branch_counts()["question_evidence_dissimilar"] == counted
    GLOBAL_METRICS.reset()


def test_answer_checks_do_nothing_with_their_flags_off() -> None:
    service, _, _, _, _, _, _ = make_service(settings_obj=settings())

    assert asyncio.run(
        service._answer_addresses_question(
            question=UNIFORM_QUESTION,
            answer=UNIFORM_ANSWER,
            source_registry=_registry("Nhân viên kho phải đội mũ bảo hộ."),
            cited_source_labels=("SOURCE_1",),
        )
    )


# FIX 4 (i): the completeness checks and the retry they force. Invented texts only.
HOIST_TEXT = (
    "Quy dinh xe toi. Tai trong toi da cua xe toi la 2.500 kg. Day cap duoc kiem tra 2 lan moi quy."
)
HOIST_QUESTION = "Xe toi co tai trong toi da the nao?"
HOIST_ANSWER = '{"answer":"Tai trong toi da cua xe toi la 2.500 kg.","citations":["SOURCE_1"]}'


def _generation(content: str) -> LLMGenerationResult:
    return LLMGenerationResult(
        content=content, model="fake", finish_reason="stop", prompt_tokens=1,
        completion_tokens=1, response_time_ms=1,
    )  # fmt: skip


async def _hoist_answer(*contents: str, **flags: Any) -> tuple[Any, FakeLLMProvider]:
    llm = SequentialFakeLLMProvider(*(_generation(content) for content in contents))
    service, _, _, _, resolved_llm, _, _ = make_service(
        retrieval=FakeRetrievalService(retrieval_result(hit(HOIST_TEXT))),
        llm=llm,
        settings_obj=settings(**flags),
    )
    result = await service.answer_question(
        current_user=user(), session_id=chat_session().id, question=HOIST_QUESTION
    )
    return result, resolved_llm


def test_grouped_number_is_two_numbers_for_the_unit_check_until_the_flag_is_on(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    registry = _registry(HOIST_TEXT)
    answer = "Tai trong toi da cua xe toi la 2.500 kg."
    for flag, missing in ((False, True), (True, False)):
        monkeypatch.setattr(
            grounded_answer_module,
            "get_settings",
            lambda flag=flag: SimpleNamespace(rag_completeness_number_normalization_enabled=flag),
        )
        assert (
            _numeric_answer_missing_source_unit(answer=answer, source_registry=registry) is missing
        )


def test_validated_first_answer_survives_a_failed_retry_only_with_the_flag(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # The grouped-number flag (on by default) would accept "2.500 kg" without a retry.
    monkeypatch.setattr(
        grounded_answer_module,
        "get_settings",
        lambda: Settings(_env_file=None, rag_completeness_number_normalization_enabled=False),
    )
    GLOBAL_METRICS.reset()
    refused, llm = asyncio.run(_hoist_answer(HOIST_ANSWER, "__NO_ANSWER__", "__NO_ANSWER__"))
    assert llm.calls >= 2 and refused.grounding_status == GroundingStatus.NO_ANSWER

    kept, _ = asyncio.run(
        _hoist_answer(
            HOIST_ANSWER,
            "__NO_ANSWER__",
            "__NO_ANSWER__",
            rag_keep_validated_first_answer_enabled=True,
        )
    )
    assert kept.grounding_status == GroundingStatus.ANSWERED
    assert "2.500 kg" in kept.assistant_message.content
    assert GLOBAL_METRICS.answer_branch_counts()["first_answer_kept"] == 1
    GLOBAL_METRICS.reset()


def _draft(content: str, chunk: int) -> Any:
    return SimpleNamespace(
        content=content,
        grounding_status=GroundingStatus.ANSWERED,
        citations=(SimpleNamespace(chunk_id=UUID(int=chunk)),),
    )


def test_retry_abandons_the_first_answer_only_with_other_values_from_other_chunks() -> None:
    first = _draft("Ban ve duoc luu tai phong ho so 36 gio.", 1)
    assert _retry_abandons_validated_answer(
        first=first, retry=_draft("18 thang ke tu ngay ky; 750 kg.", 2)
    )
    assert not _retry_abandons_validated_answer(
        first=first, retry=_draft("Toi thieu 36 gio truoc khi huy.", 2)
    )
    assert not _retry_abandons_validated_answer(
        first=first, retry=_draft("Phong ho so mo cua 8 gio moi ngay.", 1)
    )
    assert not _retry_abandons_validated_answer(
        first=_draft("Truong kho phe duyet.", 1), retry=_draft("500 kg.", 2)
    )


def test_every_persisted_answer_counts_its_route(monkeypatch: pytest.MonkeyPatch) -> None:
    GLOBAL_METRICS.reset()
    llm_answer, _ = asyncio.run(
        _hoist_answer(HOIST_ANSWER, "__NO_ANSWER__", rag_keep_validated_first_answer_enabled=True)
    )
    assert llm_answer.grounding_status == GroundingStatus.ANSWERED
    assert GLOBAL_METRICS.answer_branch_counts()["route_llm"] == 1

    def local_generation(**_: Any) -> LLMGenerationResult:
        return LLMGenerationResult(
            content=HOIST_ANSWER, model="local-structured-value-repair", finish_reason="stop",
            prompt_tokens=0, completion_tokens=0, response_time_ms=0, provider="local",
        )  # fmt: skip

    monkeypatch.setattr(
        grounded_answer_module, "_structured_value_repair_generation", local_generation
    )
    GLOBAL_METRICS.reset()
    built, llm = asyncio.run(_hoist_answer(HOIST_ANSWER))
    counts = GLOBAL_METRICS.answer_branch_counts()
    assert built.grounding_status == GroundingStatus.ANSWERED and llm.calls == 0
    assert (counts["route_deterministic"], counts["route_llm"]) == (1, 0)
    GLOBAL_METRICS.reset()


@pytest.mark.parametrize(
    ("llm_route", "flags", "addresses"),
    [
        (True, {"rag_responsiveness_check_enabled": True}, False),  # 0.6 < 0.7: blocked
        (False, {"rag_responsiveness_check_enabled": True}, True),  # server-built: not checked
        (True, {"rag_responsiveness_check_enabled": False}, True),  # flag off
        # M1b at 0.0 only measures: the cosine is counted, nothing is blocked.
        (True, {"rag_responsiveness_check_enabled": False,
                "rag_question_evidence_similarity_enabled": True,
                "rag_question_evidence_min_similarity": 0.0}, True),
    ],
)  # fmt: skip
def test_responsiveness_check_applies_to_llm_answers_with_its_own_threshold(
    llm_route: bool, flags: dict[str, Any], addresses: bool
) -> None:
    GLOBAL_METRICS.reset()
    service, _, _, retrieval, _, _, _ = make_service(
        settings_obj=settings(rag_responsiveness_min_similarity=0.7, **flags)
    )
    retrieval.semantic_retrieval_service = SimpleNamespace(
        embedding_provider=_FixedEmbeddings((1.0, 0.0), (0.6, 0.8))
    )
    result = asyncio.run(
        service._answer_addresses_question(
            question=UNIFORM_QUESTION,
            answer=UNIFORM_ANSWER,
            source_registry=_registry("Quy định kho. Nhân viên kho phải đội mũ bảo hộ."),
            cited_source_labels=("SOURCE_1",),
            llm_route=llm_route,
        )
    )
    assert result is addresses
    computed = (flags.get("rag_responsiveness_check_enabled") and llm_route) or flags.get(
        "rag_question_evidence_similarity_enabled"
    )
    expected = {("llm" if llm_route else "local", "0.60"): 1} if computed else {}
    assert GLOBAL_METRICS.question_evidence_similarity_counts() == expected
    GLOBAL_METRICS.reset()


TERMINAL_WRONG = '{"answer":"Tai trong toi da cua xe toi la 9.900 kg.","citations":["SOURCE_1"]}'


async def _terminal_answer(
    first: str, *, low_similarity: bool = False, **flags: Any
) -> tuple[Any, Any]:
    llm = SequentialFakeLLMProvider(*(_generation(c) for c in (first, HOIST_ANSWER, HOIST_ANSWER)))
    service, _, _, retrieval, resolved_llm, _, _ = make_service(
        retrieval=FakeRetrievalService(retrieval_result(hit(HOIST_TEXT))),
        llm=llm,
        settings_obj=settings(**flags),
    )
    if low_similarity:  # cosine 0.6 for every sentence
        retrieval.semantic_retrieval_service = SimpleNamespace(
            embedding_provider=_FixedEmbeddings((1.0, 0.0), (0.6, 0.8))
        )
    result = await service.answer_question(
        current_user=user(), session_id=chat_session().id, question=HOIST_QUESTION
    )
    return result, resolved_llm


RESPONSIVENESS = {
    "rag_responsiveness_check_enabled": True,
    "rag_responsiveness_min_similarity": 0.7,
}


@pytest.mark.parametrize(
    ("first", "low_similarity", "flags", "status", "calls", "terminal"),
    [
        # Responsiveness block: regenerated without a flag, final with (a) or (b).
        (HOIST_ANSWER, True, {**RESPONSIVENESS, "rag_responsiveness_block_terminal_enabled": False},
         GroundingStatus.NO_ANSWER, 2, 0),
        (HOIST_ANSWER, True, {**RESPONSIVENESS, "rag_responsiveness_block_terminal_enabled": True},
         GroundingStatus.NO_ANSWER, 1, 1),
        (HOIST_ANSWER, True, {**RESPONSIVENESS, "rag_content_blocks_terminal_enabled": True},
         GroundingStatus.NO_ANSWER, 1, 1),
        # A claim the source contradicts: repaired without (b), final with (b); (a) leaves it.
        (TERMINAL_WRONG, False, {}, GroundingStatus.ANSWERED, 2, 0),
        (TERMINAL_WRONG, False, {"rag_responsiveness_block_terminal_enabled": True},
         GroundingStatus.ANSWERED, 2, 0),
        (TERMINAL_WRONG, False, {"rag_content_blocks_terminal_enabled": True},
         GroundingStatus.NO_ANSWER, 1, 1),
        # A format error is still retried under (b).
        ('{"answer": oops', False, {"rag_content_blocks_terminal_enabled": True},
         GroundingStatus.ANSWERED, 2, 0),
    ],
)  # fmt: skip
def test_a_content_block_on_an_llm_answer_is_final_only_with_its_flag(
    first: str,
    low_similarity: bool,
    flags: dict[str, Any],
    status: GroundingStatus,
    calls: int,
    terminal: int,
) -> None:
    GLOBAL_METRICS.reset()
    result, llm = asyncio.run(_terminal_answer(first, low_similarity=low_similarity, **flags))
    assert result.grounding_status == status
    assert llm.calls == calls
    assert GLOBAL_METRICS.answer_branch_counts()["terminal_block"] == terminal
    GLOBAL_METRICS.reset()


def test_a_blocked_server_built_answer_is_not_final(monkeypatch: pytest.MonkeyPatch) -> None:
    def wrong_local_generation(**_: Any) -> LLMGenerationResult:
        return LLMGenerationResult(
            content=TERMINAL_WRONG, model="local-structured-value-repair", finish_reason="stop",
            prompt_tokens=0, completion_tokens=0, response_time_ms=0, provider="local",
        )  # fmt: skip

    monkeypatch.setattr(
        grounded_answer_module, "_structured_value_repair_generation", wrong_local_generation
    )
    GLOBAL_METRICS.reset()
    result, llm = asyncio.run(
        _terminal_answer(HOIST_ANSWER, rag_content_blocks_terminal_enabled=True)
    )
    # The server-built candidate fails validation; the LLM path still runs and answers.
    assert result.grounding_status == GroundingStatus.ANSWERED and llm.calls >= 1
    assert GLOBAL_METRICS.answer_branch_counts()["terminal_block"] == 0
    GLOBAL_METRICS.reset()


@pytest.mark.parametrize(("terminal", "status", "calls"), [
    (False, GroundingStatus.ANSWERED, 2),
    (True, GroundingStatus.NO_ANSWER, 1),
])  # fmt: skip
def test_compound_claim_rejected_for_its_content_is_final_with_content_terminal(
    terminal: bool, status: GroundingStatus, calls: int
) -> None:
    def generation(content: str) -> LLMGenerationResult:
        return LLMGenerationResult(
            content=content, model="fake", finish_reason="stop", prompt_tokens=1,
            completion_tokens=1, response_time_ms=1,
        )  # fmt: skip

    async def scenario() -> tuple[Any, Any]:
        second_hit = replace(
            hit("Security timeout is 15 minutes."),
            chunk_id=UUID("00000000-0000-0000-0000-000000000102"),
            document_id=UUID("00000000-0000-0000-0000-000000000202"),
            document_title="Security policy",
        )
        llm = SequentialFakeLLMProvider(
            generation(
                '{"claims":[{"claim_id":"CLAIM_1","answer":"Remote limit is 2 days.",'
                '"citations":["SOURCE_1","SOURCE_2"]},'
                '{"claim_id":"CLAIM_2","answer":"Security timeout is 5 minutes.",'
                '"citations":["SOURCE_1","SOURCE_2"]}]}'
            ),
            generation(
                '{"claims":[{"claim_id":"CLAIM_2","answer":"Security timeout is 15 minutes.",'
                '"citations":["SOURCE_1"]}]}'
            ),
        )
        service, _, _, _, resolved_llm, _, _ = make_service(
            retrieval=FakeRetrievalService(
                (retrieval_result(hit("Remote limit is 2 days.")), retrieval_result(second_hit))
            ),
            llm=llm,
            citation_validation=FakeCitationValidationService(),
            settings_obj=settings(rag_content_blocks_terminal_enabled=terminal),
        )
        result = await service.answer_question(
            current_user=user(),
            session_id=chat_session().id,
            question="What is the remote limit and how many minutes is security timeout?",
        )
        return result, resolved_llm

    result, llm = asyncio.run(scenario())
    # "5 minutes" contradicts the source: a content failure, so (b) does not repair it.
    assert result.grounding_status == status
    assert llm.calls == calls


def _compound_partial_scenario(
    claims_json: str, *responses: str, embeddings: Any = None, **flags: Any
) -> Any:
    def generation(content: str) -> LLMGenerationResult:
        return LLMGenerationResult(
            content=content, model="fake", finish_reason="stop", prompt_tokens=1,
            completion_tokens=1, response_time_ms=1,
        )  # fmt: skip

    async def scenario() -> tuple[Any, Any]:
        second_hit = replace(
            hit("Security timeout is 15 minutes."),
            chunk_id=UUID("00000000-0000-0000-0000-000000000102"),
            document_id=UUID("00000000-0000-0000-0000-000000000202"),
        )
        llm = SequentialFakeLLMProvider(*(generation(c) for c in (claims_json, *responses)))
        service, _, _, retrieval, resolved_llm, _, _ = make_service(
            retrieval=FakeRetrievalService(
                (retrieval_result(hit("Remote limit is 2 days.")), retrieval_result(second_hit))
            ),
            llm=llm,
            citation_validation=FakeCitationValidationService(),
            settings_obj=settings(**flags),
        )
        if embeddings is not None:
            retrieval.semantic_retrieval_service = SimpleNamespace(embedding_provider=embeddings)
        result = await service.answer_question(
            current_user=user(),
            session_id=chat_session().id,
            question="What is the remote limit and how many minutes is security timeout?",
        )
        return result, resolved_llm

    return asyncio.run(scenario())


ONLY_CLAIM_1 = (
    '{"claims":[{"claim_id":"CLAIM_1","answer":"Remote limit is 2 days.",'
    '"citations":["SOURCE_1","SOURCE_2"]}]}'
)


def test_compound_partial_answer_states_the_validated_part_and_flags_the_other() -> None:
    GLOBAL_METRICS.reset()
    result, llm = _compound_partial_scenario(
        ONLY_CLAIM_1, "__NO_ANSWER__", rag_compound_partial_answer_enabled=True
    )
    content = result.assistant_message.content
    assert result.grounding_status == GroundingStatus.ANSWERED and llm.calls == 2
    assert content.startswith("Remote limit is 2 days.")
    assert "Chưa xác minh được từ tài liệu bạn được phép truy cập:" in content
    assert "minutes" in content and "15" not in content  # nothing made up for the open part
    assert GLOBAL_METRICS.answer_branch_counts()["compound_partial_answer"] == 1
    GLOBAL_METRICS.reset()


def test_compound_partial_answer_needs_one_validated_part() -> None:
    nothing_valid = (
        '{"claims":[{"claim_id":"CLAIM_1","answer":"Remote limit is 9 days.",'
        '"citations":["SOURCE_1"]}]}'
    )
    result, _ = _compound_partial_scenario(
        nothing_valid, "__NO_ANSWER__", rag_compound_partial_answer_enabled=True
    )
    assert result.grounding_status == GroundingStatus.NO_ANSWER


def test_compound_partial_with_content_terminal_does_not_regenerate_a_content_failure() -> None:
    contradicted = (
        '{"claims":[{"claim_id":"CLAIM_1","answer":"Remote limit is 2 days.",'
        '"citations":["SOURCE_1","SOURCE_2"]},{"claim_id":"CLAIM_2",'
        '"answer":"Security timeout is 5 minutes.","citations":["SOURCE_1","SOURCE_2"]}]}'
    )
    result, llm = _compound_partial_scenario(
        contradicted,
        '{"claims":[{"claim_id":"CLAIM_2","answer":"Security timeout is 15 minutes.",'
        '"citations":["SOURCE_2"]}]}',
        rag_compound_partial_answer_enabled=True,
        rag_content_blocks_terminal_enabled=True,
    )
    # CLAIM_2 contradicts its source: not repaired, reported as unverified.
    assert llm.calls == 1
    assert result.grounding_status == GroundingStatus.ANSWERED
    assert "5 minutes" not in result.assistant_message.content
    assert "Chưa xác minh được" in result.assistant_message.content


class _RemoteOnlyEmbeddings:
    """Cosine 1.0 for evidence about the remote limit, 0.6 for any other sentence."""

    def embed_query(self, text: str) -> Any:
        return SimpleNamespace(values=(1.0, 0.0))

    def embed_passages(self, texts: Any) -> Any:
        vector = (1.0, 0.0) if "Remote" in texts[0] else (0.6, 0.8)
        return SimpleNamespace(vectors=[SimpleNamespace(values=vector)])


BOTH_CLAIMS_VALID = (
    '{"claims":[{"claim_id":"CLAIM_1","answer":"Remote limit is 2 days.",'
    '"citations":["SOURCE_1","SOURCE_2"]},{"claim_id":"CLAIM_2",'
    '"answer":"Security timeout is 15 minutes.","citations":["SOURCE_1","SOURCE_2"]}]}'
)
PER_CLAIM = {
    "rag_compound_partial_answer_enabled": True,
    "rag_responsiveness_check_enabled": True,
    "rag_responsiveness_min_similarity": 0.7,
}


def test_each_kept_claim_must_address_its_own_part() -> None:
    GLOBAL_METRICS.reset()
    result, llm = _compound_partial_scenario(
        BOTH_CLAIMS_VALID, embeddings=_RemoteOnlyEmbeddings(), **PER_CLAIM
    )
    content = result.assistant_message.content
    # CLAIM_2 passed the validator but its evidence is too far from its part (0.6 < 0.7).
    assert result.grounding_status == GroundingStatus.ANSWERED and llm.calls == 1
    assert content.startswith("Remote limit is 2 days.")
    assert "15 minutes" not in content and "Chưa xác minh được" in content
    assert GLOBAL_METRICS.answer_branch_counts()["claim_unresponsive"] == 1
    GLOBAL_METRICS.reset()


def test_no_responsive_claim_ends_at_no_answer_without_a_retry() -> None:
    GLOBAL_METRICS.reset()
    result, llm = _compound_partial_scenario(
        BOTH_CLAIMS_VALID,
        BOTH_CLAIMS_VALID,
        embeddings=_FixedEmbeddings((1.0, 0.0), (0.6, 0.8)),
        **PER_CLAIM,
    )
    counts = GLOBAL_METRICS.answer_branch_counts()
    assert result.grounding_status == GroundingStatus.NO_ANSWER and llm.calls == 1
    assert (counts["claim_unresponsive"], counts["terminal_block"]) == (2, 1)
    GLOBAL_METRICS.reset()


def test_claims_are_not_checked_one_by_one_without_partial_answers() -> None:
    result, _ = _compound_partial_scenario(
        BOTH_CLAIMS_VALID,
        embeddings=_FixedEmbeddings((1.0, 0.0), (0.6, 0.8)),
        rag_responsiveness_check_enabled=True,
        rag_responsiveness_min_similarity=0.7,
    )
    assert result.grounding_status == GroundingStatus.ANSWERED
    assert "15 minutes" in result.assistant_message.content
