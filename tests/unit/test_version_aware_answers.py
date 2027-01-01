"""RAG_VERSION_AWARE_ENABLED (DEC-047 version item, DEC-044). Invented documents only."""

from __future__ import annotations

import asyncio
from dataclasses import replace
from datetime import date
from typing import Any
from uuid import UUID

import pytest

from app.chat.context_builder import render_source_context_item
from app.chat.models import GroundingStatus
from app.citations.models import PromptSource
from app.models import CitationSourceType
from app.repositories.document_repository import VersionFacts
from app.services import grounded_answer_service as gas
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

OLD, NEW, OTHER = UUID(int=1), UUID(int=2), UUID(int=3)
AS_OF = date(2026, 12, 15)


def _facts(new_from: date) -> dict[UUID, VersionFacts]:
    def fact(**fields: Any) -> VersionFacts:
        base = dict(code="QD-KHO-01", version="1.0", title="Quy dinh kho", department="Phong Kho",
                    effective_from=date(2025, 1, 1), effective_to=None, lifecycle="ACTIVE",
                    supersedes_id=None)  # fmt: skip
        return VersionFacts(**{**base, **fields})

    return {
        OLD: fact(),
        NEW: fact(version="2.0", effective_from=new_from, supersedes_id=OLD),
        OTHER: fact(code="KH-2027", effective_from=date(2027, 1, 1)),
    }


def _hit(document: int, text: str) -> Any:
    return replace(hit(text), chunk_id=UUID(int=100 + document), document_id=UUID(int=document))


@pytest.mark.parametrize(("new_from", "kept"), [(date(2027, 1, 1), OLD), (date(2026, 12, 1), NEW)])
def test_of_two_retrieved_versions_only_the_one_that_applies_stays(new_from: date, kept) -> None:
    hits = (_hit(1, "a"), _hit(2, "b"), _hit(3, "c"))
    applying = gas._versions_that_apply(hits, _facts(new_from), as_of=AS_OF)
    assert [h.document_id for h in applying] == [kept, OTHER]


def test_a_version_alone_is_kept_whatever_its_dates() -> None:
    hits = (_hit(2, "b"),)
    assert gas._versions_that_apply(hits, _facts(date(2027, 1, 1)), as_of=AS_OF) == hits


def test_the_note_says_the_status_on_the_reference_date() -> None:
    note = gas._version_note(_facts(date(2027, 1, 1))[NEW], as_of=AS_OF)
    assert note == (
        "QD-KHO-01 v2.0; department: Phong Kho; in force from 01/01/2027 to -; "
        "status on 15/12/2026: not yet in force; lifecycle: ACTIVE"
    )


def test_the_source_block_shows_the_note_only_when_known() -> None:
    source = PromptSource(
        marker="[SOURCE_1]", source_type=CitationSourceType.INTERNAL, document_title="Quy dinh kho",
        text="Kho mo cua luc 7 gio.", page_numbers=(1,), start_page=1, end_page=1, hybrid_score=1.0,
        chunk_id=UUID(int=101), document_id=OLD,
    )  # fmt: skip
    assert "Document:" not in render_source_context_item(source)
    noted = render_source_context_item(replace(source, document_note="QD-KHO-01 v2.0"))
    assert "Document title: Quy dinh kho\nDocument: QD-KHO-01 v2.0\nPage: 1" in noted


def _ask(monkeypatch: pytest.MonkeyPatch, content: str, *, on: bool) -> tuple:
    monkeypatch.setattr(gas, "retrieval_as_of", lambda: (AS_OF, "EVAL_AS_OF_DATE"))
    llm = SequentialFakeLLMProvider(_generation(content))
    hits = (
        _hit(1, "Quy dinh kho ban 1. Kho mo cua luc 7 gio."),
        _hit(2, "Quy dinh kho ban 2. Kho mo cua luc 6 gio."),
        _hit(3, "Ke hoach 2027. Kho moi mo cua luc 8 gio."),
    )
    service, _, _, _, resolved_llm, _, _ = make_service(
        retrieval=FakeRetrievalService(retrieval_result(*hits[:2])),
        llm=llm,
        citation_validation=StrictCitationValidation(),
        settings_obj=settings(rag_answer_mode="simple", rag_version_aware_enabled=on),
    )

    async def version_facts(self: Any, ids: set[UUID]) -> dict[UUID, VersionFacts]:
        return {k: v for k, v in _facts(date(2027, 1, 1)).items() if k in ids}

    monkeypatch.setattr(gas.GroundedAnswerService, "_version_facts", version_facts)
    result = asyncio.run(
        service.answer_question(
            current_user=user(), session_id=chat_session().id, question="Kho mo cua luc may gio?"
        )
    )
    return result, resolved_llm


def test_the_prompt_keeps_the_version_in_force_and_shows_its_facts(monkeypatch) -> None:
    result, llm = _ask(monkeypatch, "Kho mo cua luc 7 gio [SOURCE_1].", on=True)

    prompt = llm.message_history[0][1].content
    assert "Kho mo cua luc 6 gio" not in prompt
    assert "Document: QD-KHO-01 v1.0; department: Phong Kho" in prompt
    assert result.grounding_status == GroundingStatus.ANSWERED


def test_without_the_flag_both_versions_reach_the_prompt(monkeypatch) -> None:
    _, llm = _ask(monkeypatch, "Kho mo cua luc 7 gio [SOURCE_1].", on=False)
    prompt = llm.message_history[0][1].content
    assert "Kho mo cua luc 6 gio" in prompt and "Document: QD-KHO-01" not in prompt


def _citation(document_id: UUID, order: int) -> Any:
    return type("Citation", (), {"document_id": document_id, "citation_order": order})()


def test_an_answer_citing_a_document_not_yet_in_force_says_so_with_its_citation(
    monkeypatch,
) -> None:
    monkeypatch.setattr(gas, "retrieval_as_of", lambda: (AS_OF, "EVAL_AS_OF_DATE"))
    draft = gas._AnswerDraft(
        content="Kho cu mo cua luc 7 gio [1]. Kho moi mo cua luc 8 gio [2].",
        grounding_status=GroundingStatus.ANSWERED,
        retrieved_chunk_count=1, response_time_ms=1, prompt_tokens=1, completion_tokens=1,
        citations=(_citation(OLD, 1), _citation(OTHER, 2)),
    )  # fmt: skip
    noted = gas._with_validity_notes(draft, _facts(date(2027, 1, 1)), ended_note=False)
    note = "Lưu ý: KH-2027 v1.0 chưa có hiệu lực, áp dụng từ 01/01/2027 [2]."
    assert noted.content == f"{draft.content}\n\n{note}"
    # DEC-048: the note is a cited sentence, never a "verified" one without a source.
    segments = gas.answer_segments(noted.content, question="Kho mo cua?", citation_ids=[1, 2])
    assert (segments[-1]["kind"], segments[-1]["citation_ids"]) == ("verified", [2])
    unchanged = gas._with_validity_notes(
        replace(draft, citations=(_citation(OLD, 1),)),
        _facts(date(2027, 1, 1)),
        ended_note=False,
    )
    assert unchanged.content == draft.content


def _noted(
    monkeypatch: pytest.MonkeyPatch,
    facts: dict[UUID, VersionFacts],
    cited: tuple[UUID, ...],
    *,
    ended_note: bool = True,
    status: GroundingStatus = GroundingStatus.ANSWERED,
) -> tuple[str, str]:
    """The answer before and after the notes of its cited documents."""
    monkeypatch.setattr(gas, "retrieval_as_of", lambda: (AS_OF, "EVAL_AS_OF_DATE"))
    draft = gas._AnswerDraft(
        content="Kho mo cua luc 7 gio.", grounding_status=status, retrieved_chunk_count=1,
        response_time_ms=1, prompt_tokens=1, completion_tokens=1,
        citations=tuple(_citation(d, n) for n, d in enumerate(cited, start=1)),
    )  # fmt: skip
    noted = gas._with_validity_notes(draft, facts, ended_note=ended_note)
    return draft.content, noted.content


ENDED = date(2026, 12, 14)  # the day before AS_OF
ENDED_NOTE = "Lưu ý: QD-KHO-01 v1.0 đã hết hiệu lực sau ngày 14/12/2026 [1]."


@pytest.mark.parametrize(
    ("ends", "note"),
    [(ENDED, ENDED_NOTE), (AS_OF, None), (date(2026, 12, 16), None), (None, None)],
    ids=["ended", "last day", "still in force", "no end date"],
)
def test_an_answer_citing_a_document_that_has_ended_says_so(monkeypatch, ends, note) -> None:
    facts = _facts(date(2027, 1, 1))
    facts[OLD] = replace(facts[OLD], effective_to=ends)
    before, after = _noted(monkeypatch, facts, (OLD,))
    assert after == (f"{before}\n\n{note}" if note else before)
    if note:  # as DEC-048: a cited sentence, never a "verified" one without a source
        last = gas.answer_segments(after, question="Kho mo cua?", citation_ids=[1])[-1]
        assert (last["kind"], last["citation_ids"]) == ("verified", [1])


def test_the_note_on_an_ended_document_is_off_by_default(monkeypatch) -> None:
    assert settings().rag_ended_document_note_enabled is False
    facts = _facts(date(2027, 1, 1))
    facts[OLD] = replace(facts[OLD], effective_to=ENDED)
    before, after = _noted(monkeypatch, facts, (OLD,), ended_note=False)
    assert after == before


def test_two_ended_documents_get_a_note_each_and_one_cited_twice_gets_one(monkeypatch) -> None:
    facts = _facts(date(2025, 1, 1))
    for document_id in (OLD, OTHER):
        facts[document_id] = replace(
            facts[document_id], effective_from=date(2025, 1, 1), effective_to=ENDED
        )
    before, after = _noted(monkeypatch, facts, (OLD, OTHER, OLD))
    other = "Lưu ý: KH-2027 v1.0 đã hết hiệu lực sau ngày 14/12/2026 [2]."
    assert after == f"{before}\n\n{ENDED_NOTE} {other}"


def test_a_refusal_gets_no_note(monkeypatch) -> None:
    facts = _facts(date(2027, 1, 1))
    facts[OLD] = replace(facts[OLD], effective_to=ENDED)
    before, after = _noted(monkeypatch, facts, (OLD,), status=GroundingStatus.NO_ANSWER)
    assert after == before


def test_the_two_notes_never_speak_of_the_same_document(monkeypatch) -> None:
    facts = _facts(date(2027, 1, 1))
    facts[OLD] = replace(facts[OLD], effective_to=ENDED)
    before, after = _noted(monkeypatch, facts, (OLD, OTHER))
    coming = "Lưu ý: KH-2027 v1.0 chưa có hiệu lực, áp dụng từ 01/01/2027 [2]."
    assert after == f"{before}\n\n{ENDED_NOTE} {coming}"
    # The upload refuses such dates; an old row that has them still gets one note.
    facts[OTHER] = replace(facts[OTHER], effective_to=ENDED)
    assert _noted(monkeypatch, facts, (OTHER,))[1].count("Lưu ý") == 1


def _ask_about_an_ended_document(
    monkeypatch: pytest.MonkeyPatch, *, on: bool, hidden_successor: bool = False
) -> tuple:
    """The new version exists or not; the asker may not read it, so retrieval never returns it."""
    monkeypatch.setattr(gas, "retrieval_as_of", lambda: (AS_OF, "EVAL_AS_OF_DATE"))
    facts = {OLD: replace(_facts(AS_OF)[OLD], effective_to=ENDED)}
    if hidden_successor:
        facts[NEW] = _facts(date(2026, 12, 15))[NEW]
    service, _, _, _, llm, _, _ = make_service(
        retrieval=FakeRetrievalService(
            retrieval_result(_hit(1, "Quy dinh kho ban 1. Kho mo cua luc 7 gio."))
        ),
        llm=SequentialFakeLLMProvider(_generation("Kho mo cua luc 7 gio [SOURCE_1].")),
        citation_validation=StrictCitationValidation(citations=(_citation(OLD, 1),)),
        settings_obj=settings(
            rag_answer_mode="simple",
            rag_version_aware_enabled=True,
            rag_ended_document_note_enabled=on,
        ),
    )

    async def version_facts(self: Any, ids: set[UUID]) -> dict[UUID, VersionFacts]:
        return {k: v for k, v in facts.items() if k in ids}

    monkeypatch.setattr(gas.GroundedAnswerService, "_version_facts", version_facts)
    result = asyncio.run(
        service.answer_question(
            current_user=user(), session_id=chat_session().id, question="Gio nao kho mo cua?"
        )
    )
    return result, [[(m.role, m.content) for m in sent] for sent in llm.message_history]


def test_the_flag_changes_the_answer_and_not_what_the_llm_reads(monkeypatch) -> None:
    off, sent_off = _ask_about_an_ended_document(monkeypatch, on=False)
    on, sent_on = _ask_about_an_ended_document(monkeypatch, on=True)
    assert sent_on == sent_off and len(sent_on) == 1
    plain = off.assistant_message.content
    assert "hết hiệu lực" not in plain
    assert on.assistant_message.content == f"{plain}\n\n{ENDED_NOTE}"


def test_a_newer_version_the_asker_may_not_read_changes_nothing(monkeypatch, caplog) -> None:
    caplog.set_level("DEBUG")
    alone, sent_alone = _ask_about_an_ended_document(monkeypatch, on=True)
    logged_alone = [r.getMessage() for r in caplog.records]
    caplog.clear()
    hidden, sent = _ask_about_an_ended_document(monkeypatch, on=True, hidden_successor=True)
    assert hidden.assistant_message.content == alone.assistant_message.content
    assert hidden.assistant_message.content.endswith(ENDED_NOTE)
    assert sent == sent_alone
    assert [r.getMessage() for r in caplog.records] == logged_alone
    assert not any(str(NEW) in f"{r.getMessage()} {r.__dict__}" for r in caplog.records)


def test_a_document_without_dates_or_another_version_gets_no_note() -> None:
    def source(document_id: UUID) -> PromptSource:
        return PromptSource(
            marker=f"[SOURCE_{document_id.int}]", source_type=CitationSourceType.INTERNAL,
            document_title="Quy dinh", text="Noi dung.", page_numbers=(1,), start_page=1,
            end_page=1, hybrid_score=1.0, chunk_id=UUID(int=200 + document_id.int),
            document_id=document_id,
        )  # fmt: skip

    plain = VersionFacts(code="RD-01", version="1", title="Quy dinh", department=None,
                         effective_from=None, effective_to=None, lifecycle="ACTIVE",
                         supersedes_id=None)  # fmt: skip
    facts = {**_facts(date(2027, 1, 1)), UUID(int=4): plain}
    registry = gas.PromptSourceRegistry(sources=tuple(source(UUID(int=n)) for n in (1, 4)))
    notes = [s.document_note for s in gas._with_version_notes(registry, facts, as_of=AS_OF).sources]
    assert notes[0] is not None and notes[0].startswith("QD-KHO-01 v1.0")
    assert notes[1] is None
