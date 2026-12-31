"""RAG_VERSION_COUNTERPART_ENABLED and RAG_VERSION_FILTER_IN_QUERY_ENABLED (parts 1 and 4 of
docs/design/version-retrieval.md): the mechanism set on an in-memory library.
test_version_counterpart_postgres.py runs it on PostgreSQL."""

from __future__ import annotations

import asyncio
import json
import logging
from collections.abc import Mapping
from datetime import date
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from uuid import NAMESPACE_URL, UUID, uuid5

import pytest

from app.citations.models import PromptSourceRegistry
from app.citations.parser import parse_citation_markers
from app.core.exceptions import ChatRetrievalFailedError
from app.observability.metrics import GLOBAL_METRICS
from app.repositories.document_repository import VersionFacts
from app.retrieval.models import HybridRetrievalHit, HybridRetrievalResult
from app.services import claim_evidence_validation_service as validation
from app.services import grounded_answer_service as gas
from scripts.diagnostics import ablation_patches as patches
from tests import version_mechanism_set as mechanism
from tests.unit.test_grounded_answer_service import (
    FakeCitationValidationService,
    make_service,
    settings,
    user,
)
from tests.version_mechanism_set import PART_1, PART_4, Case, Outcome, Version


def _id(version: Version) -> UUID:
    return uuid5(NAMESPACE_URL, version.key)


class Library:
    """The versions the asker's queries can see, and the two lookups the service makes."""

    def __init__(self, case: Case, family: Mapping[str, Version]) -> None:
        self.case, self.family, self.searches = case, family, 0
        self.excluded: list[frozenset[UUID]] = []
        self.retrieved: set[str] = set()
        self.versions = [*family.values(), *mechanism.FILLERS]

    def _found(self, version: Version) -> bool:
        return (
            mechanism.may_read(self.case.account, version)
            and version.ready
            and version.lifecycle != "DRAFT"
        )

    async def retrieve(self, *, query: str, current_user: Any, top_k: int,
                       document_ids: frozenset[UUID] | None = None,
                       excluded_document_ids: frozenset[UUID] = frozenset()) -> Any:  # fmt: skip
        self.searches += 1
        self.excluded.append(excluded_document_ids)
        if self.case.search_fails and self.searches == 2:
            raise RuntimeError("the second retrieval is down")
        scored = [
            (score, version, index)
            for version in self.versions
            if self._found(version)
            and (document_ids is None or _id(version) in document_ids)
            and _id(version) not in excluded_document_ids
            for index, score in enumerate(mechanism.similarities(self.case, version))
        ]
        scored.sort(key=lambda row: -row[0])
        self.retrieved |= {v.key for _, v, _ in scored[:top_k]} & set(self.family)
        hits = tuple(
            HybridRetrievalHit(
                chunk_id=uuid5(NAMESPACE_URL, f"{v.key} {index}"), document_id=_id(v),
                document_title=v.title, chunk_index=index, text=v.chunks[index], page_numbers=(1,),
                start_page=1, end_page=1, token_count=9, hybrid_score=score, semantic_score=score,
                semantic_rank=1, keyword_score=None, keyword_rank=None, matched_by=("semantic",),
            )
            for score, v, index in scored[:top_k]
        )  # fmt: skip
        return HybridRetrievalResult(
            hits=hits, hit_count=len(hits), requested_top_k=top_k,
            semantic_candidate_count=len(hits), keyword_candidate_count=0,
            fused_candidate_count=len(hits), rrf_k=60, semantic_weight=1.0, keyword_weight=1.0,
        )  # fmt: skip

    def _facts(self, version: Version, **fields: Any) -> VersionFacts:
        return VersionFacts(
            code=version.code, version=version.number or None, title=version.title, department=None,
            effective_from=version.starts, effective_to=version.ends, lifecycle=version.lifecycle,
            **fields,
        )  # fmt: skip

    async def facts(self, ids: set[UUID]) -> dict[UUID, VersionFacts]:
        return {
            _id(v): self._facts(v, supersedes_id=v.replaces and _id(self.family[v.replaces]))
            for v in self.versions
            if _id(v) in ids
        }

    async def chains(self, ids: set[UUID] | None) -> dict[UUID, VersionFacts]:
        """`None`: every chain. A document without another version is in none."""

        def older(version: Version) -> set[str]:
            keys, key = set(), version.replaces
            while key is not None and key not in keys:
                keys.add(key)
                key = self.family[key].replaces
            return keys

        code = self.case.retrieved[0].split()[0]
        linked = any(v.replaces for v in self.family.values())
        touched = linked if ids is None else any(_id(v) in ids for v in self.family.values())
        ids = ids or set()
        members = [
            v for v in self.versions
            if self._found(v) and (_id(v) in ids or (touched and v.code == code))
        ]  # fmt: skip
        keys = {v.key for v in members}
        return {
            _id(v): self._facts(
                v, supersedes_id=None,
                replaces=frozenset(_id(self.family[k]) for k in older(v) & keys),
            )
            for v in members
        }  # fmt: skip


class Citations(FakeCitationValidationService):
    async def validate_and_map(
        self, *, answer: str, source_registry: PromptSourceRegistry, current_user: Any
    ) -> Any:
        self.citations = tuple(
            SimpleNamespace(
                citation_order=order, document_id=source_registry.require_marker(m).document_id
            )
            for order, m in enumerate(parse_citation_markers(answer).ordered_unique_markers, 1)
        )
        return await super().validate_and_map(
            answer=answer, source_registry=source_registry, current_user=current_user
        )


@pytest.fixture
def run(monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture) -> Any:
    def run_case(
        case: Case,
        *,
        family: Mapping[str, Version] | None = None,
        flag: str | None = PART_1,
        question: str = mechanism.QUESTION,
        **more: Any,
    ) -> Outcome:
        library = run_case.library = Library(case, case.family if family is None else family)
        llm = mechanism.EchoLLM()
        service, *_ = make_service(
            retrieval=library, llm=llm, citation_validation=Citations(),
            settings_obj=settings(**{
                "rag_answer_mode": "simple", "rag_version_aware_enabled": True,
                "chat_retrieval_top_k": mechanism.TOP_K, **({flag: True} if flag else {}), **more,
            }),
        )  # fmt: skip
        monkeypatch.setattr(gas, "retrieval_as_of", lambda: (case.as_of, "EVAL_AS_OF_DATE"))
        monkeypatch.setattr(service, "_version_facts", library.facts)
        monkeypatch.setattr(
            service, "_version_chains", lambda ids, current_user: library.chains(ids), raising=False
        )
        GLOBAL_METRICS.reset()
        caplog.clear()
        with caplog.at_level(logging.INFO):
            draft = asyncio.run(
                service._simple_answer_draft(current_user=user(), grounding_question=question)
            )
        run_case.retrieved = library.retrieved
        return Outcome(
            prompts=tuple(llm.prompts), answer=draft.content, status=draft.grounding_status.value,
            citations=len(draft.citations), searches=library.searches,
            counters=mechanism.counters(), logs=mechanism.logged(caplog.records),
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
    assert off.searches == 1


def test_with_the_flag_off_the_old_version_answers_and_no_chain_is_read(
    run: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(Library, "chains", None)
    outcome = run(mechanism.CASES[0], flag=None)
    assert (outcome.answer, outcome.searches) == ("Mỗi lượt được mượn 3 gói hạt giống [1].", 1)


def test_the_found_chunks_take_the_places_of_the_other_version_in_order(run: Any) -> None:
    prompt = run(mechanism.CASES[0]).prompts[0][1][1]
    newest = mechanism.VERSIONS["SK-HAT 3.0"]
    sources = prompt.split("Content:\n")[1:]
    assert sources[0].startswith(newest.chunks[0]) and sources[2].startswith(newest.chunks[1])
    assert sources[1].startswith("Phụ lục 1") and len(sources) == 5


def test_two_versions_of_one_old_version_are_one_chain(run: Any) -> None:
    """2.0 (not started) and 2.1 (started) both replace 1.0: only 2.0 was retrieved, so 2.1 is
    looked up, and it takes the places of 2.0 although neither replaces the other."""
    family = {
        "SK-RAO 1.0": Version("SK-RAO", "1.0", "Hàng rào cao 2 mét."),
        "SK-RAO 2.0": Version("SK-RAO", "2.0", "Hàng rào cao 5 mét.", "SK-RAO 1.0",
                              date(2032, 1, 1)),
        "SK-RAO 2.1": Version("SK-RAO", "2.1", "Hàng rào cao 4 mét.", "SK-RAO 1.0"),
    }  # fmt: skip
    outcome = run(Case(200, ("SK-RAO 2.0",), "all", (), 2), family=family)
    assert (outcome.answer, outcome.searches) == ("Hàng rào cao 4 mét [1].", 2)


def test_the_metric_counts_only_a_version_that_was_looked_up(run: Any) -> None:
    looked_up = ("simple_version_counterpart", 1)
    assert looked_up in run(mechanism.CASES[0]).counters
    for case in mechanism.CASES:
        if case.searches == 1 or case.search_fails:
            assert looked_up not in run(case).counters


def test_the_trace_keeps_the_retrieved_order_before_the_versions_are_applied(
    run: Any, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    trace = tmp_path / "trace.jsonl"
    monkeypatch.setenv("EVAL_SIMPLE_TRACE_FILE", str(trace))
    monkeypatch.delenv("EVAL_ORACLE_FILE", raising=False)
    names = {_id(v): v.key for v in (*mechanism.VERSIONS.values(), *mechanism.FILLERS)}

    async def codes(ids: set[UUID]) -> dict[UUID, str]:
        return {document_id: names[document_id] for document_id in ids}

    monkeypatch.setattr(patches, "_document_codes", codes)
    for method in ("_simple_validate", "_simple_answer_draft", "_simple_claim_similarity",
                   "_simple_no_answer", "_simple_apply_versions"):  # fmt: skip
        monkeypatch.setattr(gas.GroundedAnswerService, method,
                            getattr(gas.GroundedAnswerService, method))  # fmt: skip
    for name in ("value_bound_to_subject", "_simple_select_hits", "_versions_that_apply"):
        monkeypatch.setattr(gas, name, getattr(gas, name))
    for name, value in list(vars(validation).items()):
        if name.startswith("_") and callable(value):
            monkeypatch.setattr(validation, name, value)
    patches._patch_simple_trace(gas)
    run(mechanism.CASES[0])
    record = json.loads(trace.read_text("utf-8").splitlines()[-1])
    top = record["top"]
    assert (top[0]["code"], top[0]["applies"], top[0]["selected"]) == ("SK-HAT 1.0", False, False)
    assert record["selected"][0]["code"] == "SK-HAT 3.0"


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


def test_every_retrieval_of_the_question_leaves_the_same_versions_out(run: Any) -> None:
    run(
        mechanism.CASES[1], flag=PART_4, rag_simple_retrieve_per_part_enabled=True,
        question="Số gói hạt giống là bao nhiêu và giờ tắt đèn nhà kính là mấy giờ?",
    )  # fmt: skip
    old = frozenset(_id(mechanism.VERSIONS[key]) for key in ("SK-HAT 1.0", "SK-HAT 2.0"))
    assert run.library.excluded == [old, old, old]


def test_the_filter_needs_the_version_aware_flag(run: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(Library, "chains", None)
    outcome = run(mechanism.CASES[0], flag=PART_4, rag_version_aware_enabled=False)
    assert mechanism.shown(mechanism.CASES[0], outcome) == {"SK-HAT 1.0"}


def test_when_the_chains_cannot_be_read_the_answer_fails_as_a_failed_retrieval(
    run: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    async def down(self: Library, ids: set[UUID] | None) -> None:
        raise RuntimeError("the database is down")

    monkeypatch.setattr(Library, "chains", down)
    with pytest.raises(ChatRetrievalFailedError):
        run(mechanism.CASES[0], flag=PART_4)
    assert run.library.searches == 0
