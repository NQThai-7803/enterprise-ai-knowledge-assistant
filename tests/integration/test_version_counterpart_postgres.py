"""RAG_VERSION_COUNTERPART_ENABLED and RAG_VERSION_FILTER_IN_QUERY_ENABLED on PostgreSQL: the
cases of tests/version_mechanism_set.py with the real hybrid retrieval, chain query, permission
filter and citation validation."""

from __future__ import annotations

import asyncio
import logging
from collections.abc import Mapping
from dataclasses import replace
from typing import Any

import pytest
from sqlalchemy import delete
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.models import (
    Document,
    DocumentAccessScope,
    DocumentChunk,
    DocumentLifecycleStatus,
    DocumentStatus,
    User,
    UserRole,
)
from app.observability.metrics import GLOBAL_METRICS
from app.repositories import document_repository
from app.retrieval.hybrid_service import HybridRetrievalService
from app.retrieval.keyword_service import KeywordRetrievalService
from app.retrieval.semantic_service import SemanticRetrievalService
from app.services import grounded_answer_service as gas
from app.services.citation_validation_service import CitationValidationService
from tests import version_mechanism_set as mechanism
from tests.integration.retrieval_helpers import (
    FakeQueryEmbeddingProvider,
    JitOffSessionProvider,
    checksum,
    create_chunk,
    create_document,
    create_user,
    similarity_vector,
    stable_uuid,
)
from tests.unit.test_grounded_answer_service import make_service, settings
from tests.version_mechanism_set import PART_1, PART_4, Case, Outcome, Version

pytestmark = pytest.mark.integration
Factory = async_sessionmaker[AsyncSession]


async def store(session: AsyncSession, case: Case, family: Mapping[str, Version]) -> None:
    """The family and the fillers. A version the asker may not read is PRIVATE to the admin."""
    await session.execute(delete(DocumentChunk))
    await session.execute(delete(Document))
    versions = [*family.values(), *mechanism.FILLERS]
    documents = {}
    for v in versions:
        documents[v.key] = Document(
            id=stable_uuid(v.key), title=v.title, document_code=v.code,
            document_version=v.number or None, original_filename="so-tay.pdf",
            storage_key=f"tests/{stable_uuid(v.key)}.pdf", mime_type="application/pdf", file_size=1,
            checksum_sha256=checksum(v.key), uploaded_by=stable_uuid("user:versions-admin"),
            status=DocumentStatus.READY if v.ready else DocumentStatus.PROCESSING,
            access_scope=(
                DocumentAccessScope.ORGANIZATION
                if mechanism.may_read(case.account, v)
                else DocumentAccessScope.PRIVATE
            ),
            effective_from=v.starts, effective_to=v.ends,
            lifecycle_status=DocumentLifecycleStatus(v.lifecycle),
        )  # fmt: skip
    session.add_all(documents.values())
    await session.flush()
    for v in versions:
        documents[v.key].supersedes_document_id = v.replaces and documents[v.replaces].id
        for index, (text, score) in enumerate(
            zip(v.chunks, mechanism.similarities(case, v), strict=True)
        ):
            session.add(DocumentChunk(
                id=stable_uuid(f"{v.key} {index}"), document_id=documents[v.key].id,
                chunk_index=index, text=text, token_count=9, character_count=len(text),
                page_numbers=[1], start_page=1, end_page=1, overlap_token_count=0,
                content_sha256=checksum(text), embedding=similarity_vector(score),
                embedding_provider="sentence_transformers", embedding_model="fake-model",
                embedding_dimensions=384,
            ))  # fmt: skip
    await session.commit()


class Counting:
    """The real hybrid retrieval, counted; the second one fails when the case asks for it."""

    def __init__(self, service: HybridRetrievalService, *, second_fails: bool) -> None:
        self.service, self.second_fails, self.searches = service, second_fails, 0
        self.documents: set[Any] = set()

    async def retrieve(self, **kwargs: Any) -> Any:
        self.searches += 1
        if self.second_fails and self.searches == 2:
            raise RuntimeError("the second retrieval is down")
        result = await self.service.retrieve(**kwargs)
        self.documents |= {hit.document_id for hit in result.hits}
        return result


def hybrid(factory: Factory, config: Any) -> HybridRetrievalService:
    sessions = JitOffSessionProvider(factory)
    return HybridRetrievalService(
        settings=config,
        semantic_retrieval_service=SemanticRetrievalService(
            settings=config, embedding_provider=FakeQueryEmbeddingProvider(),
            session_provider=sessions,
        ),
        keyword_retrieval_service=KeywordRetrievalService(
            settings=config, session_provider=sessions
        ),
    )  # fmt: skip


@pytest.fixture
def run(
    async_session_factory_for_tests: Factory,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> Any:
    factory = async_session_factory_for_tests

    async def scenario(case: Case, family: Mapping[str, Version], flag: str | None) -> tuple:
        async with factory() as session:
            asker = await session.get(User, stable_uuid("user:versions-asker"))
            if asker is None:
                await create_user(session, "versions-admin", role=UserRole.ADMIN)
                asker = await create_user(session, "versions-asker")
            await store(session, case, family)
        config = settings(
            rag_answer_mode="simple", rag_version_aware_enabled=True,
            chat_retrieval_top_k=mechanism.TOP_K, **({flag: True} if flag else {}),
        )  # fmt: skip
        retrieval = Counting(hybrid(factory, config), second_fails=case.search_fails)
        llm = mechanism.EchoLLM()
        service, *_ = make_service(
            retrieval=retrieval, llm=llm, settings_obj=config,
            citation_validation=CitationValidationService(
                session_provider=factory, settings=config
            ),
        )  # fmt: skip
        service.session_provider = factory
        caplog.clear()
        GLOBAL_METRICS.reset()
        with caplog.at_level(logging.INFO):
            draft = await service._simple_answer_draft(
                current_user=asker, grounding_question=mechanism.QUESTION
            )
        return draft, llm, retrieval

    def run_case(
        case: Case,
        *,
        family: Mapping[str, Version] | None = None,
        flag: str | None = PART_1,
    ) -> Outcome:
        monkeypatch.setattr(gas, "retrieval_as_of", lambda: (case.as_of, "EVAL_AS_OF_DATE"))
        draft, llm, retrieval = asyncio.run(
            scenario(case, case.family if family is None else family, flag)
        )
        run_case.retrieved = {k for k in case.family if stable_uuid(k) in retrieval.documents}
        return Outcome(
            prompts=tuple(llm.prompts), answer=draft.content, status=draft.grounding_status.value,
            citations=len(draft.citations), searches=retrieval.searches,
            counters=mechanism.counters(),
            logs=mechanism.logged(r for r in caplog.records if r.name.startswith("app.")),
        )  # fmt: skip

    yield run_case
    GLOBAL_METRICS.reset()


@pytest.mark.parametrize("case", mechanism.CASES, ids=str)
def test_the_version_that_applies_reaches_the_prompt(case: Case, run: Any) -> None:
    mechanism.check(case, run(case))


@pytest.mark.parametrize("case", mechanism.HIDDEN_CASES, ids=str)
def test_a_hidden_version_changes_nothing_that_shows(case: Case, run: Any) -> None:
    assert run(case) == run(case, family=mechanism.without_hidden(case))


@pytest.mark.parametrize(
    "case",
    [c for c in (*mechanism.CASES, *mechanism.BOTH_RETRIEVED) if c.like_flag_off],
    ids=str,
)
def test_where_nothing_is_missing_the_prompt_equals_the_flag_off(case: Case, run: Any) -> None:
    on, off = run(case), run(case, flag=None)
    assert on.prompts == off.prompts and on.answer == off.answer


def test_a_retrieval_limited_to_documents_keeps_the_permission_filter(
    async_session_factory_for_tests: Factory,
) -> None:
    """Both branches: the word "khinhkhicau" is in every text, and the vectors are near."""

    async def scenario() -> tuple:
        async with async_session_factory_for_tests() as session:
            admin = await create_user(session, "scope-admin", role=UserRole.ADMIN)
            asker = await create_user(session, "scope-asker")
            shared = {"uploader": admin, "access_scope": DocumentAccessScope.ORGANIZATION}
            wanted = await create_document(session, "scope-wanted", **shared)
            other = await create_document(session, "scope-other", **shared)
            hidden = await create_document(session, "scope-hidden", uploader=admin)
            for n, document in enumerate((wanted, other, hidden)):
                await create_chunk(
                    session, f"scope-{n}", document=document, text=f"khinhkhicau bay {n}",
                    similarity=0.7 + n / 10,
                )  # fmt: skip
        service = hybrid(async_session_factory_for_tests, settings())
        found = [
            await service.retrieve(
                query="khinhkhicau", current_user=asker, top_k=5, document_ids=frozenset(ids)
            )
            for ids in ({wanted.id}, {wanted.id, hidden.id}, {hidden.id})
        ]
        without = await service.retrieve(
            query="khinhkhicau", current_user=asker, top_k=5,
            excluded_document_ids=frozenset({other.id}),
        )  # fmt: skip
        return wanted.id, found, without

    wanted, (alone, with_hidden, only_hidden), without = asyncio.run(scenario())
    assert [(h.document_id, h.matched_by) for h in without.hits] == [
        (wanted, ("semantic", "keyword"))
    ]
    assert [(h.document_id, h.matched_by) for h in alone.hits] == [
        (wanted, ("semantic", "keyword"))
    ]
    assert [h.document_id for h in with_hidden.hits] == [wanted]
    assert only_hidden.hits == ()


def test_the_chain_query_returns_nothing_of_a_hidden_version(
    async_session_factory_for_tests: Factory,
) -> None:
    async def scenario() -> tuple:
        case = next(c for c in mechanism.CASES if c.number == 4)
        async with async_session_factory_for_tests() as session:
            await create_user(session, "versions-admin", role=UserRole.ADMIN)
            asker = await create_user(session, "versions-asker")
            await store(session, case, case.family)
            facts = await document_repository.version_chains(
                session, {stable_uuid("SK-HAT 1.0"), stable_uuid("SK-PHU1 ")}, current_user=asker
            )
            by_id = await document_repository.version_facts_by_id(session, set(facts))
            every = await document_repository.version_chains(session, None, current_user=asker)
            return facts, by_id, every

    facts, by_id, every = asyncio.run(scenario())
    assert {key: replace(fact, replaces=frozenset()) for key, fact in facts.items()} == {
        key: replace(fact, supersedes_id=None) for key, fact in by_id.items()
    }  # what the notes read is the same with the flag on and off
    first, middle, last, filler = map(
        stable_uuid, ("SK-HAT 1.0", "SK-HAT 2.0", "SK-HAT 3.0", "SK-PHU1 ")
    )
    assert set(facts) == {first, last, filler}
    assert facts[last].replaces == {first} and facts[first].replaces == frozenset()
    assert str(middle) not in repr(facts)
    # Part 4 asks for every chain at once: the same facts, without the documents that have none.
    assert every == {first: facts[first], last: facts[last]}


# Part 4: the version filter inside the query.


@pytest.mark.parametrize("case", mechanism.FILTER_CASES, ids=str)
def test_the_filter_leaves_the_version_that_applies(case: Case, run: Any) -> None:
    mechanism.check(case, run(case, flag=PART_4))


@pytest.mark.parametrize("case", mechanism.FOUND_CASES, ids=str)
def test_a_version_the_question_finds_is_the_only_one_in_the_prompt(case: Case, run: Any) -> None:
    """ "Finds": with the flag off both are retrieved, and the one that applies is selected."""
    off = run(case, flag=None)
    assert run.retrieved == set(case.retrieved)
    assert mechanism.shown(case, off) >= set(case.expected)

    mechanism.check(case, run(case, flag=PART_4))


@pytest.mark.parametrize("case", mechanism.MISSED_CASES, ids=str)
def test_a_version_the_question_misses_is_not_lifted_and_no_other_one_stays(
    case: Case, run: Any
) -> None:
    outcome = run(case, flag=PART_4)
    assert (mechanism.shown(case, outcome), outcome.searches) == (set(), 1)


@pytest.mark.parametrize("case", mechanism.HIDDEN_CASES, ids=str)
def test_the_filter_shows_nothing_of_a_hidden_version(case: Case, run: Any) -> None:
    assert run(case, flag=PART_4) == run(case, family=mechanism.without_hidden(case), flag=PART_4)


@pytest.mark.parametrize(
    "case", [c for c in mechanism.FILTER_CASES if c.like_flag_off and c.number != 21], ids=str
)
def test_where_nothing_is_left_out_the_prompt_equals_the_flag_off(case: Case, run: Any) -> None:
    on, off = run(case, flag=PART_4), run(case, flag=None)
    assert on.prompts == off.prompts and on.answer == off.answer


@pytest.mark.parametrize("case", mechanism.BOTH_RETRIEVED, ids=str)
def test_a_version_left_out_takes_no_place_among_the_candidates(case: Case, run: Any) -> None:
    """Filtered after the retrieval, its two chunks leave two of the six places empty."""
    on, off = (run(case, flag=flag).prompts[0][1][1] for flag in (PART_4, None))
    assert (off.count("Content:\n"), on.count("Content:\n")) == (4, 5)
